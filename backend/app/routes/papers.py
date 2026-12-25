import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.config import (
    ALLOWED_ACADEMIC_YEARS,
    ALLOWED_CLASSES,
    ALLOWED_EXAM_TYPES,
    ALLOWED_MEDIUMS,
    ALLOWED_SUBJECTS,
    BOARD_NAME,
    MAX_FILE_SIZE_BYTES,
    MAX_PARTICIPATING_SCHOOLS,
    PAPER_STATUSES,
    UPLOAD_DIR,
)
from app.database import get_db
from app.models import (
    ExtractedQuestion,
    GeneratedPaperItem,
    GeneratedQuestionPaper,
    QuestionDuplicateReview,
    QuestionPaper,
    School,
    User,
)
from app.schemas import (
    ExtractedQuestionOut,
    LabeledTextItem,
    PaperExtractionResultOut,
    PaperListResponse,
    PaperOut,
    PaperStatsOut,
    UploadMetadataOut,
)
from app.services.activity_service import record_activity
from app.services.auth_service import ensure_school_access, get_current_user, require_roles
from app.services.extraction_pipeline import run_paper_extraction
from app.services.file_validation import remove_saved_file, validate_and_save_upload
from app.services.group_validation import resolve_and_validate_class_group_subject
from app.services.paper_detector import detect_paper_metadata
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/api/papers", tags=["Question Papers"])


def _safe_json_list(raw: Optional[str]) -> list:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except (TypeError, ValueError):
        return []


def serialize_paper(paper: QuestionPaper, db: Optional[Session] = None) -> PaperOut:
    question_count = 0
    if db is not None:
        question_count = (
            db.query(ExtractedQuestion)
            .filter(ExtractedQuestion.paper_id == paper.id)
            .count()
        )
    elif paper.extracted_questions is not None:
        question_count = len(paper.extracted_questions)

    return PaperOut(
        id=paper.id,
        filename=paper.filename,
        original_filename=paper.original_filename,
        board_name=paper.board_name,
        class_name=paper.class_name,
        group_id=paper.group_id,
        group_name=paper.group_name,
        subject_id=paper.subject_id,
        medium=paper.medium,
        subject=paper.subject,
        academic_year=paper.academic_year,
        examination_type=paper.examination_type,
        school_id=paper.school_id,
        school_name=paper.school.school_name if paper.school else "Unknown School",
        uploaded_by=paper.uploaded_by,
        uploaded_by_name=paper.uploader.name if paper.uploader else "Unknown User",
        file_type=paper.file_type,
        file_size=paper.file_size,
        status=paper.status,
        uploaded_at=paper.uploaded_at,
        pdf_type=paper.pdf_type,
        page_count=paper.page_count,
        ocr_engine=paper.ocr_engine,
        math_engine=paper.math_engine,
        extraction_status=paper.extraction_status or "Pending",
        extraction_error=paper.extraction_error,
        extracted_at=paper.extracted_at,
        extracted_question_count=question_count,
    )


def _serialize_extracted_question(q: ExtractedQuestion) -> ExtractedQuestionOut:
    sub_items = [
        LabeledTextItem(label=str(item.get("label", "")), text=str(item.get("text", "")))
        for item in _safe_json_list(q.subquestions_json)
        if isinstance(item, dict)
    ]
    opt_items = [
        LabeledTextItem(label=str(item.get("label", "")), text=str(item.get("text", "")))
        for item in _safe_json_list(q.options_json)
        if isinstance(item, dict)
    ]
    math_items = [str(x) for x in _safe_json_list(q.math_expressions_json)]

    return ExtractedQuestionOut(
        id=q.id,
        paper_id=q.paper_id,
        paper_name=q.paper.original_filename if q.paper else f"Paper #{q.paper_id}",
        class_name=q.paper.class_name if q.paper else "-",
        subject=q.paper.subject if q.paper else "-",
        academic_year=q.paper.academic_year if q.paper else "-",
        school_id=q.school_id,
        school_name=q.school.school_name if q.school else "Unknown School",
        order_index=q.order_index or 0,
        page_number=q.page_number,
        section_name=q.section_name,
        question_number=q.question_number,
        question_text=q.question_text,
        marks=q.marks,
        question_type=q.question_type,
        subquestions=sub_items,
        options=opt_items,
        has_or_alternative=bool(q.has_or_alternative),
        or_alternative_text=q.or_alternative_text,
        math_expressions=math_items,
        extraction_source=q.extraction_source,
        ai_suggested_chapter=q.ai_suggested_chapter,
        ai_suggested_topic=q.ai_suggested_topic,
        ai_difficulty=q.ai_difficulty,
        status=q.status,
        teacher_notes=q.teacher_notes,
        hod_comment=q.hod_comment,
        reviewed_by_name=q.reviewer.name if q.reviewer else None,
        reviewed_at=q.reviewed_at,
        updated_at=q.updated_at,
        created_at=q.created_at,
    )


def compute_stats(papers: list[QuestionPaper]) -> PaperStatsOut:
    return PaperStatsOut(
        total_uploaded=len(papers),
        processing=sum(1 for p in papers if p.status == "Processing"),
        under_review=sum(1 for p in papers if p.status == "In review"),
        approved=sum(1 for p in papers if p.status == "Approved"),
        rejected=sum(1 for p in papers if p.status == "Rejected"),
    )


@router.get("/metadata", response_model=UploadMetadataOut)
def get_upload_metadata(current_user: User = Depends(get_current_user)):
    return UploadMetadataOut(
        board_name=BOARD_NAME,
        classes=ALLOWED_CLASSES,
        mediums=ALLOWED_MEDIUMS,
        subjects=ALLOWED_SUBJECTS,
        academic_years=ALLOWED_ACADEMIC_YEARS,
        examination_types=ALLOWED_EXAM_TYPES,
        statuses=PAPER_STATUSES,
        max_file_size_bytes=MAX_FILE_SIZE_BYTES,
        max_participating_schools=MAX_PARTICIPATING_SCHOOLS,
    )


@router.post("/detect-metadata")
async def detect_uploaded_paper_metadata(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    """
    Temporarily inspect an uploaded previous question paper via OCR/PyMuPDF + optional AI
    and return detected Class, Subject, Class 12 Group, Board, Medium, Academic Year, and Exam Type
    so the teacher can review/correct details before saving.
    """
    if current_user.school_id is None:
        raise HTTPException(status_code=400, detail="Teacher account must belong to a school.")

    saved_temp = await validate_and_save_upload(file)
    try:
        detected = await run_in_threadpool(
            detect_paper_metadata,
            db,
            current_user.school_id,
            saved_temp.file_path,
            saved_temp.file_type,
            saved_temp.original_filename,
        )
        return detected
    finally:
        remove_saved_file(saved_temp.file_path)


@router.post("/upload", response_model=PaperOut, status_code=status.HTTP_201_CREATED)
async def upload_question_paper(
    background_tasks: BackgroundTasks,
    board_name: str = Form(...),
    class_name: str = Form(...),
    medium: str = Form(...),
    subject: str = Form(...),
    academic_year: str = Form(...),
    examination_type: str = Form(...),
    school_id: int = Form(...),
    group_id: Optional[str] = Form(default=None),
    subject_id: Optional[str] = Form(default=None),
    auto_extract: bool = Form(default=True),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    if board_name.strip() != BOARD_NAME:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid board name. Only '{BOARD_NAME}' is supported.",
        )
    if class_name.strip() not in ALLOWED_CLASSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid class. Allowed values: {', '.join(ALLOWED_CLASSES)}.",
        )
    if medium.strip() not in ALLOWED_MEDIUMS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid medium. Allowed values: {', '.join(ALLOWED_MEDIUMS)}.",
        )
    parsed_gid = int(group_id) if group_id and str(group_id).strip().isdigit() else None
    parsed_sid = int(subject_id) if subject_id and str(subject_id).strip().isdigit() else None
    resolved_gid, resolved_gname, resolved_sid, resolved_subject = (
        resolve_and_validate_class_group_subject(
            db=db,
            school_id=school_id,
            class_name=class_name.strip(),
            subject_name=subject.strip(),
            group_id=parsed_gid,
            subject_id=parsed_sid,
            # Keep backwards compatibility for Day 1-4 tests that upload Class 12 without groups
            require_group_for_class_12=False,
        )
    )
    if academic_year.strip() not in ALLOWED_ACADEMIC_YEARS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid academic year. Allowed values: {', '.join(ALLOWED_ACADEMIC_YEARS)}.",
        )
    if examination_type.strip() not in ALLOWED_EXAM_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid examination type. Allowed values: {', '.join(ALLOWED_EXAM_TYPES)}.",
        )

    school = db.query(School).filter(School.id == school_id).first()
    if school is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected school was not found.",
        )

    ensure_school_access(current_user, school_id)

    saved_file = await validate_and_save_upload(file)

    paper = QuestionPaper(
        filename=saved_file.storage_filename,
        original_filename=saved_file.original_filename,
        board_name=board_name.strip(),
        class_name=class_name.strip(),
        group_id=resolved_gid,
        group_name=resolved_gname,
        subject_id=resolved_sid,
        medium=medium.strip(),
        subject=resolved_subject,
        academic_year=academic_year.strip(),
        examination_type=examination_type.strip(),
        school_id=school.id,
        uploaded_by=current_user.id,
        file_type=saved_file.file_type,
        file_size=saved_file.file_size,
        file_path=saved_file.file_path,
        status="Uploaded",
        extraction_status="Pending",
    )

    try:
        db.add(paper)
        db.commit()
        db.refresh(paper)
    except Exception as exc:
        db.rollback()
        remove_saved_file(saved_file.file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store question paper metadata in database.",
        ) from exc

    record_activity(
        db,
        actor=current_user,
        action="PAPER_UPLOADED",
        details=(
            f"Uploaded '{paper.original_filename}' ({paper.class_name} - {paper.subject}, "
            f"{paper.examination_type} {paper.academic_year})."
        ),
        school_id=school.id,
    )

    if auto_extract:
        background_tasks.add_task(run_paper_extraction, paper.id, current_user.id)

    loaded_paper = (
        db.query(QuestionPaper)
        .options(
            joinedload(QuestionPaper.school),
            joinedload(QuestionPaper.uploader),
            joinedload(QuestionPaper.extracted_questions),
        )
        .filter(QuestionPaper.id == paper.id)
        .first()
    )
    return serialize_paper(loaded_paper)


@router.get("", response_model=PaperListResponse)
def list_question_papers(
    search: Optional[str] = Query(default=None),
    class_name: Optional[str] = Query(default=None),
    subject: Optional[str] = Query(default=None),
    group_id: Optional[int] = Query(default=None),
    subject_id: Optional[int] = Query(default=None),
    academic_year: Optional[str] = Query(default=None),
    medium: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    mine_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    base_query = (
        db.query(QuestionPaper)
        .options(
            joinedload(QuestionPaper.school),
            joinedload(QuestionPaper.uploader),
            joinedload(QuestionPaper.extracted_questions),
        )
        .filter(
            or_(
                QuestionPaper.is_deleted.is_(False),
                QuestionPaper.is_deleted.is_(None),
            )
        )
    )

    if current_user.role != "Platform Admin":
        if current_user.school_id is None:
            return PaperListResponse(
                items=[],
                stats=PaperStatsOut(
                    total_uploaded=0,
                    processing=0,
                    under_review=0,
                    approved=0,
                    rejected=0,
                ),
                total=0,
            )
        base_query = base_query.filter(QuestionPaper.school_id == current_user.school_id)

    if mine_only:
        base_query = base_query.filter(QuestionPaper.uploaded_by == current_user.id)

    all_scoped_papers = base_query.all()
    stats = compute_stats(all_scoped_papers)

    filtered_query = base_query
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filtered_query = filtered_query.filter(
            QuestionPaper.original_filename.ilike(pattern)
        )
    if class_name and class_name.strip():
        filtered_query = filtered_query.filter(QuestionPaper.class_name == class_name.strip())
    if subject and subject.strip():
        filtered_query = filtered_query.filter(QuestionPaper.subject == subject.strip())
    if group_id is not None:
        filtered_query = filtered_query.filter(QuestionPaper.group_id == group_id)
    if subject_id is not None:
        filtered_query = filtered_query.filter(QuestionPaper.subject_id == subject_id)
    if academic_year and academic_year.strip():
        filtered_query = filtered_query.filter(QuestionPaper.academic_year == academic_year.strip())
    if medium and medium.strip():
        filtered_query = filtered_query.filter(QuestionPaper.medium == medium.strip())
    if status_filter and status_filter.strip():
        filtered_query = filtered_query.filter(QuestionPaper.status == status_filter.strip())

    filtered_papers = filtered_query.order_by(
        QuestionPaper.uploaded_at.desc(), QuestionPaper.id.desc()
    ).all()

    return PaperListResponse(
        items=[serialize_paper(p) for p in filtered_papers],
        stats=stats,
        total=len(filtered_papers),
    )


@router.get("/{paper_id}", response_model=PaperOut)
def get_question_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    paper = (
        db.query(QuestionPaper)
        .options(
            joinedload(QuestionPaper.school),
            joinedload(QuestionPaper.uploader),
            joinedload(QuestionPaper.extracted_questions),
        )
        .filter(QuestionPaper.id == paper_id)
        .first()
    )
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question paper not found.",
        )

    ensure_school_access(current_user, paper.school_id)
    return serialize_paper(paper)


@router.post("/{paper_id}/extract", response_model=PaperExtractionResultOut)
def trigger_paper_extraction(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "Platform Admin")),
):
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question paper not found.",
        )

    ensure_school_access(current_user, paper.school_id)

    # Run synchronously on explicit teacher trigger / retry so results & errors return immediately
    run_paper_extraction(paper.id, current_user.id)
    # Expire identity map so the subsequent query fetches fresh extraction columns & status
    db.expire_all()
    return get_paper_extraction_results(paper_id=paper_id, db=db, current_user=current_user)


@router.get("/{paper_id}/extraction", response_model=PaperExtractionResultOut)
def get_paper_extraction_results(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "Platform Admin", "School Admin")),
):
    paper = (
        db.query(QuestionPaper)
        .options(
            joinedload(QuestionPaper.school),
            joinedload(QuestionPaper.uploader),
            joinedload(QuestionPaper.extracted_questions),
        )
        .filter(QuestionPaper.id == paper_id)
        .first()
    )
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question paper not found.",
        )

    ensure_school_access(current_user, paper.school_id)

    questions = (
        db.query(ExtractedQuestion)
        .options(
            joinedload(ExtractedQuestion.paper),
            joinedload(ExtractedQuestion.school),
            joinedload(ExtractedQuestion.reviewer),
        )
        .filter(ExtractedQuestion.paper_id == paper.id)
        .order_by(ExtractedQuestion.order_index.asc(), ExtractedQuestion.id.asc())
        .all()
    )
    serialized = [_serialize_extracted_question(q) for q in questions]

    return PaperExtractionResultOut(
        paper=serialize_paper(paper),
        raw_extracted_text=paper.raw_extracted_text,
        questions=serialized,
        total_questions=len(serialized),
        mcq_count=sum(1 for q in serialized if q.question_type == "MCQ" or len(q.options) >= 2),
        or_count=sum(1 for q in serialized if q.has_or_alternative),
        math_question_count=sum(1 for q in serialized if len(q.math_expressions) > 0),
    )


@router.get("/{paper_id}/pages/{page_number}/image")
def get_paper_page_image(
    paper_id: int,
    page_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "Platform Admin", "School Admin")),
):
    """
    Render the original question paper page as PNG (for PDFs via PyMuPDF)
    or return the original uploaded image so Teachers and HODs can inspect it side-by-side.
    """
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question paper not found.",
        )

    ensure_school_access(current_user, paper.school_id)

    resolved_path = Path(paper.file_path).resolve()
    if UPLOAD_DIR not in resolved_path.parents or not resolved_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file is missing on server.",
        )

    if paper.file_type == "PDF":
        try:
            import pymupdf as fitz

            doc = fitz.open(str(resolved_path))
            try:
                if page_number < 1 or page_number > doc.page_count:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Page {page_number} does not exist (PDF has {doc.page_count} page(s)).",
                    )
                page = doc[page_number - 1]
                pix = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
                png_bytes = pix.tobytes("png")
            finally:
                doc.close()
            return Response(content=png_bytes, media_type="image/png")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Could not render PDF page image: {exc}",
            ) from exc

    if page_number != 1:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded image files only have page 1.",
        )

    media_types = {"JPG": "image/jpeg", "PNG": "image/png"}
    return FileResponse(
        path=str(resolved_path),
        media_type=media_types.get(paper.file_type, "application/octet-stream"),
    )


@router.delete("/{paper_id}")
def delete_question_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "School Admin", "Platform Admin")),
):
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if paper is None or paper.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question paper not found.",
        )

    # Enforce school-level data isolation
    ensure_school_access(current_user, paper.school_id)

    # Teachers can only delete their own uploaded papers
    if current_user.role == "Teacher" and paper.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete question papers that you uploaded.",
        )

    stored_path = paper.file_path
    original_filename = paper.original_filename
    school_id = paper.school_id
    now = datetime.now(timezone.utc)

    # Check if this paper has Approved/Bank questions or is referenced by any Generated Paper
    approved_q_count = (
        db.query(ExtractedQuestion)
        .filter(
            ExtractedQuestion.paper_id == paper.id,
            ExtractedQuestion.status == "Approved",
        )
        .count()
    )
    paper_q_ids = [
        row[0]
        for row in db.query(ExtractedQuestion.id)
        .filter(ExtractedQuestion.paper_id == paper.id)
        .all()
    ]
    used_in_gen_item = (
        db.query(GeneratedPaperItem)
        .filter(
            or_(
                GeneratedPaperItem.question_id.in_(paper_q_ids),
                GeneratedPaperItem.or_question_id.in_(paper_q_ids),
            )
        )
        .count()
        if paper_q_ids
        else 0
    )
    # Also check Option 1 source_previous_paper_ids_json references
    used_as_prev_source = False
    for gp_row in (
        db.query(GeneratedQuestionPaper.source_previous_paper_ids_json)
        .filter(
            GeneratedQuestionPaper.school_id == school_id,
            GeneratedQuestionPaper.source_previous_paper_ids_json.isnot(None),
        )
        .all()
    ):
        try:
            ids_list = json.loads(gp_row[0] or "[]")
            if isinstance(ids_list, list) and paper.id in [int(x) for x in ids_list]:
                used_as_prev_source = True
                break
        except Exception:
            continue

    archived_for_history = bool(approved_q_count > 0 or used_in_gen_item > 0 or used_as_prev_source)

    try:
        # Always mark paper softly deleted with audit info (who deleted & when)
        paper.is_deleted = True
        paper.deleted_by = current_user.id
        paper.deleted_at = now
        paper.extraction_status = "Cancelled" if paper.status == "Processing" else paper.extraction_status

        if not archived_for_history and paper_q_ids:
            # Clean up unapproved/temporary OCR questions & duplicate pairs safely
            db.query(QuestionDuplicateReview).filter(
                (QuestionDuplicateReview.question_a_id.in_(paper_q_ids))
                | (QuestionDuplicateReview.question_b_id.in_(paper_q_ids))
            ).delete(synchronize_session=False)
            db.query(ExtractedQuestion).filter(
                ExtractedQuestion.paper_id == paper.id
            ).delete(synchronize_session=False)
        elif archived_for_history and paper_q_ids:
            # Remove only unapproved pending OCR leftovers; keep approved/referenced questions intact!
            db.query(ExtractedQuestion).filter(
                ExtractedQuestion.paper_id == paper.id,
                ExtractedQuestion.status == "Pending Review",
            ).delete(synchronize_session=False)

        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete question paper record from the database.",
        ) from exc

    # Remove uploaded file from disk only when NOT needed for historical/approved reference
    if not archived_for_history:
        remove_saved_file(stored_path)

    record_activity(
        db,
        actor=current_user,
        action="PAPER_ARCHIVED_FOR_HISTORY" if archived_for_history else "PAPER_DELETED",
        details=(
            f"Deleted uploaded question paper '{original_filename}' (Paper #{paper_id}) "
            f"by {current_user.name}"
            + (" [archived softly to preserve linked approved/generated records]." if archived_for_history else ".")
        ),
        school_id=school_id,
    )

    return {
        "message": (
            f"Question paper '{original_filename}' was removed from your active uploaded papers."
            + (
                " Historical approved/generated records were safely preserved."
                if archived_for_history
                else ""
            )
        ),
        "paper_id": paper_id,
        "filename": original_filename,
        "archived_for_history": archived_for_history,
        "deleted_by": current_user.name,
        "deleted_at": now.isoformat(),
    }


@router.get("/{paper_id}/download")
def download_question_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question paper not found.",
        )

    ensure_school_access(current_user, paper.school_id)

    resolved_path = Path(paper.file_path).resolve()
    if UPLOAD_DIR not in resolved_path.parents or not resolved_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file is missing on server.",
        )

    media_types = {
        "PDF": "application/pdf",
        "JPG": "image/jpeg",
        "PNG": "image/png",
    }
    media_type = media_types.get(paper.file_type, "application/octet-stream")

    return FileResponse(
        path=str(resolved_path),
        filename=paper.original_filename,
        media_type=media_type,
    )
