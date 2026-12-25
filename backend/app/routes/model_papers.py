from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload
from starlette.concurrency import run_in_threadpool

from app.config import (
    ALLOWED_ACADEMIC_YEARS,
    ALLOWED_CLASSES,
    ALLOWED_EXAM_TYPES,
    ALLOWED_MEDIUMS,
    BOARD_NAME,
    UPLOAD_DIR,
)
from app.database import get_db
from app.models import ModelExaminationPaper, User
from app.services.activity_service import record_activity
from app.services.auth_service import ensure_school_access, require_roles
from app.services.file_validation import remove_saved_file, validate_and_save_upload
from app.services.group_validation import resolve_and_validate_class_group_subject
from app.services.paper_detector import detect_paper_metadata

router = APIRouter(prefix="/api/model-papers", tags=["Model Examination Papers"])


class ModelPaperUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    class_name: Optional[str] = Field(default=None, max_length=50)
    group_id: Optional[int] = None
    subject_id: Optional[int] = None
    subject: Optional[str] = Field(default=None, max_length=100)
    medium: Optional[str] = Field(default=None, max_length=50)
    academic_year: Optional[str] = Field(default=None, max_length=20)
    examination_type: Optional[str] = Field(default=None, max_length=100)
    max_marks: Optional[int] = Field(default=None, ge=1)
    duration: Optional[str] = Field(default=None, min_length=1, max_length=60)
    status: Optional[str] = Field(default=None, pattern="^(Active|Archived)$")
    notes: Optional[str] = Field(default=None, max_length=2000)


def _serialize_model_paper(p: ModelExaminationPaper) -> dict:
    page_count = 1
    if p.file_type == "PDF":
        try:
            import pymupdf as fitz

            resolved = Path(p.file_path).resolve()
            if UPLOAD_DIR in resolved.parents and resolved.is_file():
                doc = fitz.open(str(resolved))
                page_count = max(1, doc.page_count)
                doc.close()
        except Exception:
            page_count = 1

    return {
        "id": p.id,
        "school_id": p.school_id,
        "school_name": p.school.school_name if p.school else "Unknown School",
        "uploaded_by_name": p.uploader.name if p.uploader else "Unknown User",
        "title": p.title,
        "original_filename": p.original_filename,
        "file_type": p.file_type,
        "file_size": p.file_size,
        "page_count": page_count,
        "board_name": p.board_name,
        "class_name": p.class_name,
        "group_id": p.group_id,
        "group_name": p.group_name,
        "subject_id": p.subject_id,
        "subject": p.subject,
        "medium": p.medium,
        "academic_year": p.academic_year,
        "examination_type": p.examination_type,
        "max_marks": p.max_marks,
        "duration": p.duration,
        "status": p.status,
        "notes": p.notes,
        "created_at": p.created_at,
        "updated_at": p.updated_at,
    }


@router.post("/detect-metadata")
async def detect_model_paper_metadata(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD")),
):
    if current_user.school_id is None:
        raise HTTPException(status_code=400, detail="HOD account must belong to a school.")

    saved_temp = await validate_and_save_upload(file)
    try:
        return await run_in_threadpool(
            detect_paper_metadata,
            db,
            current_user.school_id,
            saved_temp.file_path,
            saved_temp.file_type,
            saved_temp.original_filename,
        )
    finally:
        remove_saved_file(saved_temp.file_path)


@router.get("")
def list_model_papers(
    search: Optional[str] = Query(default=None),
    class_name: Optional[str] = Query(default=None),
    group_id: Optional[int] = Query(default=None),
    subject: Optional[str] = Query(default=None),
    academic_year: Optional[str] = Query(default=None),
    examination_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD", "Teacher", "School Admin", "Platform Admin")),
):
    query = db.query(ModelExaminationPaper).options(
        joinedload(ModelExaminationPaper.school),
        joinedload(ModelExaminationPaper.uploader),
    )

    if current_user.role != "Platform Admin":
        if current_user.school_id is None:
            return []
        query = query.filter(ModelExaminationPaper.school_id == current_user.school_id)

    # Teachers see only Active model papers relevant to their school
    if current_user.role == "Teacher":
        query = query.filter(ModelExaminationPaper.status == "Active")
    elif status_filter and status_filter.strip() and status_filter.strip() != "All":
        query = query.filter(ModelExaminationPaper.status == status_filter.strip())

    if class_name and class_name.strip():
        query = query.filter(ModelExaminationPaper.class_name == class_name.strip())
    if group_id is not None:
        query = query.filter(ModelExaminationPaper.group_id == group_id)
    if subject and subject.strip():
        query = query.filter(ModelExaminationPaper.subject == subject.strip())
    if academic_year and academic_year.strip():
        query = query.filter(ModelExaminationPaper.academic_year == academic_year.strip())
    if examination_type and examination_type.strip():
        query = query.filter(ModelExaminationPaper.examination_type == examination_type.strip())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            (ModelExaminationPaper.title.ilike(pattern))
            | (ModelExaminationPaper.original_filename.ilike(pattern))
        )

    rows = query.order_by(
        ModelExaminationPaper.updated_at.desc(), ModelExaminationPaper.id.desc()
    ).all()
    return [_serialize_model_paper(p) for p in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_model_paper(
    title: str = Form(...),
    class_name: str = Form(...),
    subject: str = Form(...),
    academic_year: str = Form(...),
    examination_type: str = Form(default="Model Exam"),
    max_marks: int = Form(default=100),
    duration: str = Form(default="3 Hours"),
    medium: str = Form(default="English"),
    board_name: str = Form(default=BOARD_NAME),
    group_id: Optional[str] = Form(default=None),
    subject_id: Optional[str] = Form(default=None),
    notes: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD")),
):
    if current_user.school_id is None:
        raise HTTPException(status_code=400, detail="HOD account must belong to a school.")
    if class_name.strip() not in ALLOWED_CLASSES:
        raise HTTPException(status_code=400, detail=f"Invalid class. Allowed: {', '.join(ALLOWED_CLASSES)}.")
    if medium.strip() not in ALLOWED_MEDIUMS:
        raise HTTPException(status_code=400, detail=f"Invalid medium. Allowed: {', '.join(ALLOWED_MEDIUMS)}.")
    if academic_year.strip() not in ALLOWED_ACADEMIC_YEARS:
        raise HTTPException(status_code=400, detail=f"Invalid academic year. Allowed: {', '.join(ALLOWED_ACADEMIC_YEARS)}.")
    if max_marks <= 0:
        raise HTTPException(status_code=400, detail="Maximum marks must be greater than 0.")
    if not title.strip():
        raise HTTPException(status_code=400, detail="Paper title is required.")

    parsed_gid = int(group_id) if group_id and str(group_id).strip().isdigit() else None
    parsed_sid = int(subject_id) if subject_id and str(subject_id).strip().isdigit() else None
    resolved_gid, resolved_gname, resolved_sid, resolved_subject = (
        resolve_and_validate_class_group_subject(
            db=db,
            school_id=current_user.school_id,
            class_name=class_name.strip(),
            subject_name=subject.strip(),
            group_id=parsed_gid,
            subject_id=parsed_sid,
            require_group_for_class_12=False,
        )
    )

    saved_file = await validate_and_save_upload(file)
    now = datetime.now(timezone.utc)
    paper = ModelExaminationPaper(
        school_id=current_user.school_id,
        uploaded_by=current_user.id,
        title=title.strip()[:200],
        original_filename=saved_file.original_filename,
        stored_filename=saved_file.storage_filename,
        file_path=saved_file.file_path,
        file_type=saved_file.file_type,
        file_size=saved_file.file_size,
        board_name=board_name.strip() or BOARD_NAME,
        class_name=class_name.strip(),
        group_id=resolved_gid,
        group_name=resolved_gname,
        subject_id=resolved_sid,
        subject=resolved_subject,
        medium=medium.strip(),
        academic_year=academic_year.strip(),
        examination_type=examination_type.strip() or "Model Exam",
        max_marks=max_marks,
        duration=duration.strip() or "3 Hours",
        status="Active",
        notes=(notes or "").strip() or None,
        created_at=now,
        updated_at=now,
    )
    try:
        db.add(paper)
        db.commit()
        db.refresh(paper)
    except Exception as exc:
        db.rollback()
        remove_saved_file(saved_file.file_path)
        raise HTTPException(status_code=500, detail="Failed to save model examination paper.") from exc

    record_activity(
        db,
        actor=current_user,
        action="MODEL_PAPER_UPLOADED",
        details=f"Uploaded model examination paper '{paper.title}' ({paper.class_name} - {paper.subject}, {paper.max_marks}M).",
        school_id=paper.school_id,
    )

    loaded = (
        db.query(ModelExaminationPaper)
        .options(joinedload(ModelExaminationPaper.school), joinedload(ModelExaminationPaper.uploader))
        .filter(ModelExaminationPaper.id == paper.id)
        .first()
    )
    return _serialize_model_paper(loaded)


@router.get("/{paper_id}")
def get_model_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD", "Teacher", "School Admin", "Platform Admin")),
):
    paper = (
        db.query(ModelExaminationPaper)
        .options(joinedload(ModelExaminationPaper.school), joinedload(ModelExaminationPaper.uploader))
        .filter(ModelExaminationPaper.id == paper_id)
        .first()
    )
    if paper is None:
        raise HTTPException(status_code=404, detail="Model examination paper not found.")
    ensure_school_access(current_user, paper.school_id)
    if current_user.role == "Teacher" and paper.status != "Active":
        raise HTTPException(status_code=403, detail="Archived model papers are not accessible to Teachers.")
    return _serialize_model_paper(paper)


@router.put("/{paper_id}")
def update_model_paper(
    paper_id: int,
    payload: ModelPaperUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD")),
):
    paper = db.query(ModelExaminationPaper).filter(ModelExaminationPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Model examination paper not found.")
    ensure_school_access(current_user, paper.school_id)

    if payload.title is not None:
        paper.title = payload.title.strip()
    if payload.medium is not None:
        paper.medium = payload.medium.strip()
    if payload.academic_year is not None:
        paper.academic_year = payload.academic_year.strip()
    if payload.examination_type is not None:
        paper.examination_type = payload.examination_type.strip()
    if payload.max_marks is not None:
        paper.max_marks = payload.max_marks
    if payload.duration is not None:
        paper.duration = payload.duration.strip()
    if payload.status is not None:
        paper.status = payload.status
    if payload.notes is not None:
        paper.notes = payload.notes.strip() or None

    if payload.class_name is not None or payload.subject is not None or payload.group_id is not None:
        target_class = (payload.class_name or paper.class_name).strip()
        target_subject = (payload.subject or paper.subject).strip()
        target_gid = payload.group_id if payload.group_id is not None else (paper.group_id if target_class == "Class 12" else None)
        target_sid = payload.subject_id if payload.subject_id is not None else (paper.subject_id if target_class == "Class 12" else None)
        resolved_gid, resolved_gname, resolved_sid, resolved_subject = (
            resolve_and_validate_class_group_subject(
                db=db,
                school_id=paper.school_id,
                class_name=target_class,
                subject_name=target_subject,
                group_id=target_gid,
                subject_id=target_sid,
                require_group_for_class_12=False,
            )
        )
        paper.class_name = target_class
        paper.group_id = resolved_gid
        paper.group_name = resolved_gname
        paper.subject_id = resolved_sid
        paper.subject = resolved_subject

    paper.updated_at = datetime.now(timezone.utc)
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="MODEL_PAPER_UPDATED",
        details=f"Updated metadata for model examination paper '{paper.title}' (#{paper.id}).",
        school_id=paper.school_id,
    )
    loaded = (
        db.query(ModelExaminationPaper)
        .options(joinedload(ModelExaminationPaper.school), joinedload(ModelExaminationPaper.uploader))
        .filter(ModelExaminationPaper.id == paper.id)
        .first()
    )
    return _serialize_model_paper(loaded)


@router.post("/{paper_id}/replace-file")
async def replace_model_paper_file(
    paper_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD")),
):
    paper = db.query(ModelExaminationPaper).filter(ModelExaminationPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Model examination paper not found.")
    ensure_school_access(current_user, paper.school_id)

    old_path = paper.file_path
    saved_file = await validate_and_save_upload(file)
    try:
        paper.original_filename = saved_file.original_filename
        paper.stored_filename = saved_file.storage_filename
        paper.file_path = saved_file.file_path
        paper.file_type = saved_file.file_type
        paper.file_size = saved_file.file_size
        paper.updated_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        remove_saved_file(saved_file.file_path)
        raise HTTPException(status_code=500, detail="Failed to replace model paper file.") from exc

    remove_saved_file(old_path)
    record_activity(
        db,
        actor=current_user,
        action="MODEL_PAPER_FILE_REPLACED",
        details=f"Replaced document for model paper '{paper.title}' (#{paper.id}) with '{paper.original_filename}'.",
        school_id=paper.school_id,
    )
    loaded = (
        db.query(ModelExaminationPaper)
        .options(joinedload(ModelExaminationPaper.school), joinedload(ModelExaminationPaper.uploader))
        .filter(ModelExaminationPaper.id == paper.id)
        .first()
    )
    return _serialize_model_paper(loaded)


@router.post("/{paper_id}/archive")
def toggle_archive_model_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD")),
):
    paper = db.query(ModelExaminationPaper).filter(ModelExaminationPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Model examination paper not found.")
    ensure_school_access(current_user, paper.school_id)

    paper.status = "Archived" if paper.status == "Active" else "Active"
    paper.updated_at = datetime.now(timezone.utc)
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="MODEL_PAPER_STATUS_CHANGED",
        details=f"Marked model paper '{paper.title}' (#{paper.id}) as {paper.status}.",
        school_id=paper.school_id,
    )
    loaded = (
        db.query(ModelExaminationPaper)
        .options(joinedload(ModelExaminationPaper.school), joinedload(ModelExaminationPaper.uploader))
        .filter(ModelExaminationPaper.id == paper.id)
        .first()
    )
    return _serialize_model_paper(loaded)


@router.get("/{paper_id}/preview")
def preview_model_paper_page(
    paper_id: int,
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD", "Teacher", "School Admin", "Platform Admin")),
):
    paper = db.query(ModelExaminationPaper).filter(ModelExaminationPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Model examination paper not found.")
    ensure_school_access(current_user, paper.school_id)
    if current_user.role == "Teacher" and paper.status != "Active":
        raise HTTPException(status_code=403, detail="Archived model papers are not accessible to Teachers.")

    resolved = Path(paper.file_path).resolve()
    if UPLOAD_DIR not in resolved.parents or not resolved.is_file():
        raise HTTPException(status_code=404, detail="Stored model paper file is missing on server.")

    if paper.file_type == "PDF":
        try:
            import pymupdf as fitz

            doc = fitz.open(str(resolved))
            try:
                if page > doc.page_count:
                    raise HTTPException(status_code=404, detail=f"Page {page} out of range (total {doc.page_count}).")
                pix = doc[page - 1].get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
                return Response(content=pix.tobytes("png"), media_type="image/png")
            finally:
                doc.close()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to render PDF preview: {exc}") from exc

    media_types = {"JPG": "image/jpeg", "PNG": "image/png"}
    return FileResponse(path=str(resolved), media_type=media_types.get(paper.file_type, "application/octet-stream"))


@router.get("/{paper_id}/download")
def download_model_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD", "Teacher", "School Admin", "Platform Admin")),
):
    paper = db.query(ModelExaminationPaper).filter(ModelExaminationPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Model examination paper not found.")
    ensure_school_access(current_user, paper.school_id)
    if current_user.role == "Teacher" and paper.status != "Active":
        raise HTTPException(status_code=403, detail="Archived model papers are not accessible to Teachers.")

    resolved = Path(paper.file_path).resolve()
    if UPLOAD_DIR not in resolved.parents or not resolved.is_file():
        raise HTTPException(status_code=404, detail="Stored model paper file is missing on server.")

    media_types = {"PDF": "application/pdf", "JPG": "image/jpeg", "PNG": "image/png"}
    return FileResponse(
        path=str(resolved),
        filename=paper.original_filename,
        media_type=media_types.get(paper.file_type, "application/octet-stream"),
    )


@router.delete("/{paper_id}")
def delete_model_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD")),
):
    paper = db.query(ModelExaminationPaper).filter(ModelExaminationPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Model examination paper not found.")
    ensure_school_access(current_user, paper.school_id)

    title = paper.title
    school_id = paper.school_id
    stored_path = paper.file_path
    db.delete(paper)
    db.commit()
    remove_saved_file(stored_path)

    record_activity(
        db,
        actor=current_user,
        action="MODEL_PAPER_DELETED",
        details=f"Deleted model examination paper '{title}' (#{paper_id}).",
        school_id=school_id,
    )
    return {"message": f"Model examination paper '{title}' deleted successfully.", "paper_id": paper_id}
