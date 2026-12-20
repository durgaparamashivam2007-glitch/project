import json
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    ExtractedQuestion,
    QuestionDuplicateReview,
    QuestionPaper,
    SchoolSharingPolicy,
    User,
)
from app.routes.papers import compute_stats
from app.schemas import (
    DuplicateClassifyRequest,
    DuplicatePairOut,
    ExtractedQuestionCreateRequest,
    ExtractedQuestionOut,
    ExtractedQuestionUpdateRequest,
    HodOverviewOut,
    LabeledTextItem,
    QuestionApproveRequest,
    QuestionBankFiltersOut,
    QuestionMergeRequest,
    QuestionRejectRequest,
    QuestionReorderRequest,
    QuestionSplitRequest,
    SubjectApprovalSummaryOut,
    TeacherOverviewOut,
)
from app.services.activity_service import record_activity
from app.services.auth_service import ensure_school_access, require_roles
from app.services.duplicate_detector import compute_question_similarity

router = APIRouter(prefix="/api", tags=["Questions & Role Workflows"])


def _safe_json_list(raw: Optional[str]) -> list:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except (TypeError, ValueError):
        return []


def _load_question(db: Session, question_id: int) -> Optional[ExtractedQuestion]:
    return (
        db.query(ExtractedQuestion)
        .options(
            joinedload(ExtractedQuestion.paper),
            joinedload(ExtractedQuestion.school),
            joinedload(ExtractedQuestion.submitter),
            joinedload(ExtractedQuestion.reviewer),
        )
        .filter(ExtractedQuestion.id == question_id)
        .first()
    )


def _reindex_paper_questions(db: Session, paper_id: int) -> None:
    items = (
        db.query(ExtractedQuestion)
        .filter(ExtractedQuestion.paper_id == paper_id)
        .order_by(ExtractedQuestion.order_index.asc(), ExtractedQuestion.id.asc())
        .all()
    )
    for idx, item in enumerate(items, start=1):
        item.order_index = idx


def serialize_question(q: ExtractedQuestion) -> ExtractedQuestionOut:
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
        submitted_by_name=q.submitter.name if q.submitter else None,
        submitted_at=q.submitted_at,
        hod_comment=q.hod_comment,
        reviewed_by_name=q.reviewer.name if q.reviewer else None,
        reviewed_at=q.reviewed_at,
        updated_at=q.updated_at,
        created_at=q.created_at,
    )


@router.get("/teacher/overview", response_model=TeacherOverviewOut)
def get_teacher_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    my_papers = (
        db.query(QuestionPaper)
        .filter(QuestionPaper.uploaded_by == current_user.id)
        .all()
    )

    if current_user.school_id is None:
        pending_q = 0
        submitted_q = 0
        approved_q = 0
    else:
        school_questions = (
            db.query(ExtractedQuestion)
            .filter(ExtractedQuestion.school_id == current_user.school_id)
            .all()
        )
        pending_q = sum(1 for q in school_questions if q.status in {"Pending Review", "Rejected"})
        submitted_q = sum(1 for q in school_questions if q.status == "Submitted")
        approved_q = sum(1 for q in school_questions if q.status == "Approved")

    return TeacherOverviewOut(
        school_name=current_user.school.school_name if current_user.school else None,
        my_papers_count=len(my_papers),
        my_paper_stats=compute_stats(my_papers),
        extracted_pending_count=pending_q,
        submitted_to_hod_count=submitted_q,
        approved_bank_count=approved_q,
    )


@router.get("/hod/overview", response_model=HodOverviewOut)
def get_hod_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD")),
):
    if current_user.school_id is None:
        return HodOverviewOut(
            school_name=None,
            pending_reviews=0,
            submitted_reviews=0,
            approved_questions=0,
            rejected_questions=0,
            total_questions=0,
            approval_rate=0.0,
            subject_breakdown=[],
        )

    questions = (
        db.query(ExtractedQuestion)
        .options(joinedload(ExtractedQuestion.paper))
        .filter(ExtractedQuestion.school_id == current_user.school_id)
        .all()
    )

    submitted_count = sum(1 for q in questions if q.status == "Submitted")
    pending_count = sum(1 for q in questions if q.status == "Pending Review")
    approved_count = sum(1 for q in questions if q.status == "Approved")
    rejected_count = sum(1 for q in questions if q.status == "Rejected")
    reviewed_total = approved_count + rejected_count
    approval_rate = round((approved_count / reviewed_total) * 100, 1) if reviewed_total > 0 else 0.0

    by_subject: dict[str, dict[str, int]] = {}
    for q in questions:
        subj = q.paper.subject if q.paper else "Other"
        bucket = by_subject.setdefault(
            subj, {"submitted": 0, "pending": 0, "approved": 0, "rejected": 0}
        )
        if q.status == "Submitted":
            bucket["submitted"] += 1
        elif q.status == "Pending Review":
            bucket["pending"] += 1
        elif q.status == "Approved":
            bucket["approved"] += 1
        elif q.status == "Rejected":
            bucket["rejected"] += 1

    breakdown = [
        SubjectApprovalSummaryOut(
            subject=subj,
            submitted_count=counts["submitted"],
            pending_count=counts["pending"],
            approved_count=counts["approved"],
            rejected_count=counts["rejected"],
        )
        for subj, counts in sorted(by_subject.items())
    ]

    return HodOverviewOut(
        school_name=current_user.school.school_name if current_user.school else None,
        pending_reviews=submitted_count + pending_count,
        submitted_reviews=submitted_count,
        approved_questions=approved_count,
        rejected_questions=rejected_count,
        total_questions=len(questions),
        approval_rate=approval_rate,
        subject_breakdown=breakdown,
    )


@router.get("/questions", response_model=list[ExtractedQuestionOut])
def list_extracted_questions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    paper_id: Optional[int] = Query(default=None),
    subject: Optional[str] = Query(default=None),
    class_name: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher", "HOD")),
):
    query = db.query(ExtractedQuestion).options(
        joinedload(ExtractedQuestion.paper),
        joinedload(ExtractedQuestion.school),
        joinedload(ExtractedQuestion.submitter),
        joinedload(ExtractedQuestion.reviewer),
    )

    if current_user.role != "Platform Admin":
        if current_user.school_id is None:
            return []
        query = query.filter(ExtractedQuestion.school_id == current_user.school_id)

    if paper_id is not None:
        query = query.filter(ExtractedQuestion.paper_id == paper_id)

    if status_filter and status_filter.strip():
        query = query.filter(ExtractedQuestion.status == status_filter.strip())

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(ExtractedQuestion.question_text.ilike(pattern))

    questions = query.order_by(
        ExtractedQuestion.paper_id.desc(),
        ExtractedQuestion.order_index.asc(),
        ExtractedQuestion.id.asc(),
    ).all()

    results = []
    for q in questions:
        if subject and subject.strip() and (not q.paper or q.paper.subject != subject.strip()):
            continue
        if class_name and class_name.strip() and (not q.paper or q.paper.class_name != class_name.strip()):
            continue
        results.append(serialize_question(q))
    return results


@router.post("/questions", response_model=ExtractedQuestionOut, status_code=status.HTTP_201_CREATED)
def create_extracted_question(
    payload: ExtractedQuestionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher")),
):
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == payload.paper_id).first()
    if paper is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question paper not found.")

    ensure_school_access(current_user, paper.school_id)

    existing_count = (
        db.query(ExtractedQuestion)
        .filter(ExtractedQuestion.paper_id == paper.id)
        .count()
    )

    question = ExtractedQuestion(
        paper_id=paper.id,
        school_id=paper.school_id,
        created_by=current_user.id,
        order_index=existing_count + 1,
        page_number=payload.page_number or 1,
        section_name=payload.section_name.strip() if payload.section_name else None,
        question_number=payload.question_number.strip(),
        question_text=payload.question_text.strip(),
        marks=payload.marks,
        question_type=payload.question_type.strip(),
        extraction_source="Manual Entry",
        ai_suggested_chapter=payload.ai_suggested_chapter.strip()
        if payload.ai_suggested_chapter
        else None,
        ai_suggested_topic=payload.ai_suggested_topic.strip()
        if payload.ai_suggested_topic
        else None,
        ai_difficulty=payload.ai_difficulty.strip() if payload.ai_difficulty else None,
        teacher_notes=payload.teacher_notes.strip() if payload.teacher_notes else None,
        status="Pending Review",
    )
    db.add(question)
    db.commit()
    db.refresh(question)

    loaded = _load_question(db, question.id)
    record_activity(
        db,
        actor=current_user,
        action="QUESTION_CREATED",
        details=f"Added {loaded.question_number} for review in '{loaded.paper.original_filename}'.",
        school_id=loaded.school_id,
    )
    return serialize_question(loaded)


@router.put("/questions/{question_id}", response_model=ExtractedQuestionOut)
def edit_extracted_question(
    question_id: int,
    payload: ExtractedQuestionUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher")),
):
    question = _load_question(db, question_id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    ensure_school_access(current_user, question.school_id)

    if payload.question_number is not None:
        question.question_number = payload.question_number.strip()
    if payload.question_text is not None:
        question.question_text = payload.question_text.strip()
    if payload.marks is not None:
        question.marks = payload.marks
    if payload.question_type is not None:
        question.question_type = payload.question_type.strip()
    if payload.section_name is not None:
        question.section_name = payload.section_name.strip() or None
    if payload.page_number is not None:
        question.page_number = payload.page_number
    if payload.options is not None:
        question.options_json = (
            json.dumps([item.model_dump() for item in payload.options])
            if payload.options
            else None
        )
    if payload.subquestions is not None:
        question.subquestions_json = (
            json.dumps([item.model_dump() for item in payload.subquestions])
            if payload.subquestions
            else None
        )
    if payload.has_or_alternative is not None:
        question.has_or_alternative = payload.has_or_alternative
    if payload.or_alternative_text is not None:
        question.or_alternative_text = payload.or_alternative_text.strip() or None
    if payload.ai_suggested_chapter is not None:
        question.ai_suggested_chapter = payload.ai_suggested_chapter.strip() or None
    if payload.ai_suggested_topic is not None:
        question.ai_suggested_topic = payload.ai_suggested_topic.strip() or None
    if payload.ai_difficulty is not None:
        question.ai_difficulty = payload.ai_difficulty.strip() or None
    if payload.teacher_notes is not None:
        question.teacher_notes = payload.teacher_notes.strip() or None

    # Saving teacher edits keeps/returns question to 'Pending Review' until explicitly submitted to HOD
    if question.status in {"Rejected", "Approved"}:
        question.status = "Pending Review"
    elif question.status == "Submitted":
        question.status = "Pending Review"
    question.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(question)

    loaded = _load_question(db, question.id)
    record_activity(
        db,
        actor=current_user,
        action="QUESTION_EDITED",
        details=f"Saved corrections for {loaded.question_number} in '{loaded.paper.original_filename}'.",
        school_id=loaded.school_id,
    )
    return serialize_question(loaded)


@router.post("/questions/{question_id}/submit", response_model=ExtractedQuestionOut)
def submit_question_to_hod(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher")),
):
    question = _load_question(db, question_id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    ensure_school_access(current_user, question.school_id)

    if question.status == "Approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already approved questions cannot be re-submitted without editing first.",
        )

    now = datetime.now(timezone.utc)
    question.status = "Submitted"
    question.submitted_by = current_user.id
    question.submitted_at = now
    question.updated_at = now
    db.commit()

    loaded = _load_question(db, question.id)
    record_activity(
        db,
        actor=current_user,
        action="QUESTION_SUBMITTED",
        details=f"Submitted {loaded.question_number} from '{loaded.paper.original_filename}' to HOD for approval.",
        school_id=loaded.school_id,
    )
    return serialize_question(loaded)


@router.post("/papers/{paper_id}/questions/submit")
def submit_all_paper_questions_to_hod(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher")),
):
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question paper not found.")

    ensure_school_access(current_user, paper.school_id)

    to_submit = (
        db.query(ExtractedQuestion)
        .filter(
            ExtractedQuestion.paper_id == paper.id,
            ExtractedQuestion.status.in_(["Pending Review", "Rejected"]),
        )
        .all()
    )
    if not to_submit:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No pending or rejected questions to submit for this paper.",
        )

    now = datetime.now(timezone.utc)
    for q in to_submit:
        q.status = "Submitted"
        q.submitted_by = current_user.id
        q.submitted_at = now
        q.updated_at = now

    paper.status = "In review"
    db.commit()

    record_activity(
        db,
        actor=current_user,
        action="PAPER_SUBMITTED_TO_HOD",
        details=f"Submitted {len(to_submit)} reviewed questions from '{paper.original_filename}' to HOD.",
        school_id=paper.school_id,
    )
    return {"submitted_count": len(to_submit), "paper_id": paper.id}


@router.post("/questions/{question_id}/split", response_model=list[ExtractedQuestionOut])
def split_question(
    question_id: int,
    payload: QuestionSplitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher")),
):
    original = _load_question(db, question_id)
    if original is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    ensure_school_access(current_user, original.school_id)

    if original.status == "Approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Approved questions cannot be split.",
        )

    # Shift subsequent questions down by +1
    later = (
        db.query(ExtractedQuestion)
        .filter(
            ExtractedQuestion.paper_id == original.paper_id,
            ExtractedQuestion.order_index > original.order_index,
        )
        .all()
    )
    for item in later:
        item.order_index += 1

    now = datetime.now(timezone.utc)
    original.question_number = payload.first_question_number.strip()
    original.question_text = payload.first_text.strip()
    original.marks = payload.first_marks
    original.status = "Pending Review"
    original.updated_at = now

    second = ExtractedQuestion(
        paper_id=original.paper_id,
        school_id=original.school_id,
        created_by=current_user.id,
        order_index=original.order_index + 1,
        page_number=original.page_number,
        section_name=original.section_name,
        question_number=payload.second_question_number.strip(),
        question_text=payload.second_text.strip(),
        marks=payload.second_marks,
        question_type=original.question_type,
        extraction_source=original.extraction_source,
        ai_suggested_chapter=original.ai_suggested_chapter,
        ai_suggested_topic=original.ai_suggested_topic,
        ai_difficulty=original.ai_difficulty,
        status="Pending Review",
        updated_at=now,
        created_at=now,
    )
    db.add(second)
    db.flush()
    _reindex_paper_questions(db, original.paper_id)
    db.commit()

    first_loaded = _load_question(db, original.id)
    second_loaded = _load_question(db, second.id)
    record_activity(
        db,
        actor=current_user,
        action="QUESTION_SPLIT",
        details=(
            f"Split question into {first_loaded.question_number} and {second_loaded.question_number} "
            f"in '{first_loaded.paper.original_filename}'."
        ),
        school_id=first_loaded.school_id,
    )
    return [serialize_question(first_loaded), serialize_question(second_loaded)]


@router.post("/questions/merge", response_model=ExtractedQuestionOut)
def merge_questions(
    payload: QuestionMergeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher")),
):
    if payload.primary_question_id == payload.secondary_question_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot merge a question with itself.",
        )

    primary = _load_question(db, payload.primary_question_id)
    secondary = _load_question(db, payload.secondary_question_id)
    if primary is None or secondary is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or both questions not found.")

    ensure_school_access(current_user, primary.school_id)
    ensure_school_access(current_user, secondary.school_id)

    if primary.paper_id != secondary.paper_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only questions from the same question paper can be merged.",
        )

    if primary.status == "Approved" or secondary.status == "Approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Approved questions cannot be merged.",
        )

    merged_text = (
        payload.merged_text.strip()
        if payload.merged_text
        else f"{primary.question_text}\n{secondary.question_text}".strip()
    )
    merged_marks = payload.merged_marks if payload.merged_marks is not None else (primary.marks + secondary.marks)
    merged_num = (
        payload.merged_question_number.strip()
        if payload.merged_question_number
        else primary.question_number
    )

    combined_subs = _safe_json_list(primary.subquestions_json) + _safe_json_list(
        secondary.subquestions_json
    )
    combined_opts = _safe_json_list(primary.options_json) + _safe_json_list(secondary.options_json)
    combined_math = list(
        dict.fromkeys(
            _safe_json_list(primary.math_expressions_json)
            + _safe_json_list(secondary.math_expressions_json)
        )
    )

    old_sec_num = secondary.question_number
    primary.question_number = merged_num
    primary.question_text = merged_text
    primary.marks = min(50, merged_marks)
    primary.subquestions_json = json.dumps(combined_subs) if combined_subs else None
    primary.options_json = json.dumps(combined_opts) if combined_opts else None
    primary.math_expressions_json = json.dumps(combined_math) if combined_math else None
    if secondary.has_or_alternative and not primary.has_or_alternative:
        primary.has_or_alternative = True
        primary.or_alternative_text = secondary.or_alternative_text
    primary.status = "Pending Review"
    primary.updated_at = datetime.now(timezone.utc)

    db.delete(secondary)
    db.flush()
    _reindex_paper_questions(db, primary.paper_id)
    db.commit()

    loaded = _load_question(db, primary.id)
    record_activity(
        db,
        actor=current_user,
        action="QUESTION_MERGED",
        details=(
            f"Merged {old_sec_num} into {loaded.question_number} "
            f"in '{loaded.paper.original_filename}'."
        ),
        school_id=loaded.school_id,
    )
    return serialize_question(loaded)


@router.post("/papers/{paper_id}/questions/reorder", response_model=list[ExtractedQuestionOut])
def reorder_paper_questions(
    paper_id: int,
    payload: QuestionReorderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher")),
):
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question paper not found.")

    ensure_school_access(current_user, paper.school_id)

    questions = (
        db.query(ExtractedQuestion)
        .filter(ExtractedQuestion.paper_id == paper.id)
        .all()
    )
    q_map = {q.id: q for q in questions}
    if set(payload.ordered_question_ids) != set(q_map.keys()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ordered_question_ids must include every question ID for this paper exactly once.",
        )

    for idx, qid in enumerate(payload.ordered_question_ids, start=1):
        q_map[qid].order_index = idx
        q_map[qid].updated_at = datetime.now(timezone.utc)

    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="QUESTIONS_REORDERED",
        details=f"Reordered {len(questions)} questions in '{paper.original_filename}'.",
        school_id=paper.school_id,
    )

    ordered = (
        db.query(ExtractedQuestion)
        .options(
            joinedload(ExtractedQuestion.paper),
            joinedload(ExtractedQuestion.school),
            joinedload(ExtractedQuestion.submitter),
            joinedload(ExtractedQuestion.reviewer),
        )
        .filter(ExtractedQuestion.paper_id == paper.id)
        .order_by(ExtractedQuestion.order_index.asc(), ExtractedQuestion.id.asc())
        .all()
    )
    return [serialize_question(q) for q in ordered]


@router.post("/questions/{question_id}/approve", response_model=ExtractedQuestionOut)
def approve_question(
    question_id: int,
    payload: QuestionApproveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "HOD")),
):
    question = _load_question(db, question_id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    ensure_school_access(current_user, question.school_id)

    now = datetime.now(timezone.utc)
    question.status = "Approved"
    question.hod_comment = payload.comment.strip() if payload.comment else "Approved by HOD."
    question.reviewed_by = current_user.id
    question.reviewed_at = now
    question.updated_at = now
    db.commit()

    loaded = _load_question(db, question.id)
    record_activity(
        db,
        actor=current_user,
        action="QUESTION_APPROVED",
        details=f"Approved {loaded.question_number} from '{loaded.paper.original_filename}'.",
        school_id=loaded.school_id,
    )
    return serialize_question(loaded)


@router.post("/questions/{question_id}/reject", response_model=ExtractedQuestionOut)
def reject_question(
    question_id: int,
    payload: QuestionRejectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "HOD")),
):
    comment = payload.comment.strip()
    if len(comment) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A rejection comment is required.",
        )

    question = _load_question(db, question_id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    ensure_school_access(current_user, question.school_id)

    now = datetime.now(timezone.utc)
    question.status = "Rejected"
    question.hod_comment = comment
    question.reviewed_by = current_user.id
    question.reviewed_at = now
    question.updated_at = now
    db.commit()

    loaded = _load_question(db, question.id)
    record_activity(
        db,
        actor=current_user,
        action="QUESTION_REJECTED",
        details=f"Rejected {loaded.question_number} from '{loaded.paper.original_filename}': {comment}",
        school_id=loaded.school_id,
    )
    return serialize_question(loaded)


def _get_allowed_bank_school_ids(db: Session, current_user: User, include_shared: bool) -> Optional[set[int]]:
    if current_user.role == "Platform Admin":
        return None
    if current_user.school_id is None:
        return set()
    allowed = {current_user.school_id}
    if include_shared:
        own_policy = (
            db.query(SchoolSharingPolicy)
            .filter(SchoolSharingPolicy.school_id == current_user.school_id)
            .first()
        )
        if own_policy and own_policy.sharing_enabled:
            shared = (
                db.query(SchoolSharingPolicy)
                .filter(SchoolSharingPolicy.sharing_enabled.is_(True))
                .all()
            )
            allowed.update(p.school_id for p in shared)
    return allowed


@router.get("/questions/bank/filters", response_model=QuestionBankFiltersOut)
def get_question_bank_filters(
    include_shared: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher", "HOD")),
):
    allowed_ids = _get_allowed_bank_school_ids(db, current_user, include_shared)
    query = (
        db.query(ExtractedQuestion)
        .options(joinedload(ExtractedQuestion.paper))
        .filter(ExtractedQuestion.status == "Approved")
    )
    if allowed_ids is not None:
        if not allowed_ids:
            return QuestionBankFiltersOut(
                classes=[],
                subjects=[],
                chapters=[],
                topics=[],
                marks_options=[],
                question_types=[],
                difficulties=[],
                academic_years=[],
            )
        query = query.filter(ExtractedQuestion.school_id.in_(allowed_ids))

    rows = query.all()
    return QuestionBankFiltersOut(
        classes=sorted({q.paper.class_name for q in rows if q.paper and q.paper.class_name}),
        subjects=sorted({q.paper.subject for q in rows if q.paper and q.paper.subject}),
        chapters=sorted({q.ai_suggested_chapter for q in rows if q.ai_suggested_chapter}),
        topics=sorted({q.ai_suggested_topic for q in rows if q.ai_suggested_topic}),
        marks_options=sorted({q.marks for q in rows if q.marks is not None}),
        question_types=sorted({q.question_type for q in rows if q.question_type}),
        difficulties=sorted({q.ai_difficulty for q in rows if q.ai_difficulty}),
        academic_years=sorted({q.paper.academic_year for q in rows if q.paper and q.paper.academic_year}),
    )


@router.get("/questions/bank", response_model=list[ExtractedQuestionOut])
def list_question_bank(
    class_name: Optional[str] = Query(default=None),
    subject: Optional[str] = Query(default=None),
    chapter: Optional[str] = Query(default=None),
    topic: Optional[str] = Query(default=None),
    marks: Optional[int] = Query(default=None),
    question_type: Optional[str] = Query(default=None),
    difficulty: Optional[str] = Query(default=None),
    academic_year: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    include_shared: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher", "HOD")),
):
    allowed_ids = _get_allowed_bank_school_ids(db, current_user, include_shared)
    query = (
        db.query(ExtractedQuestion)
        .options(
            joinedload(ExtractedQuestion.paper),
            joinedload(ExtractedQuestion.school),
            joinedload(ExtractedQuestion.submitter),
            joinedload(ExtractedQuestion.reviewer),
        )
        .filter(ExtractedQuestion.status == "Approved")
    )

    if allowed_ids is not None:
        if not allowed_ids:
            return []
        query = query.filter(ExtractedQuestion.school_id.in_(allowed_ids))

    if marks is not None:
        query = query.filter(ExtractedQuestion.marks == marks)
    if question_type and question_type.strip():
        query = query.filter(ExtractedQuestion.question_type == question_type.strip())
    if chapter and chapter.strip():
        query = query.filter(ExtractedQuestion.ai_suggested_chapter.ilike(f"%{chapter.strip()}%"))
    if topic and topic.strip():
        query = query.filter(ExtractedQuestion.ai_suggested_topic.ilike(f"%{topic.strip()}%"))
    if difficulty and difficulty.strip():
        query = query.filter(ExtractedQuestion.ai_difficulty == difficulty.strip())

    questions = query.order_by(ExtractedQuestion.reviewed_at.desc(), ExtractedQuestion.id.desc()).all()

    search_lower = search.strip().lower() if search and search.strip() else None
    results = []
    for q in questions:
        if class_name and class_name.strip() and (not q.paper or q.paper.class_name != class_name.strip()):
            continue
        if subject and subject.strip() and (not q.paper or q.paper.subject != subject.strip()):
            continue
        if academic_year and academic_year.strip() and (not q.paper or q.paper.academic_year != academic_year.strip()):
            continue
        if search_lower:
            haystack = " ".join(
                [
                    q.question_text or "",
                    q.question_number or "",
                    q.or_alternative_text or "",
                    q.ai_suggested_chapter or "",
                    q.ai_suggested_topic or "",
                    q.paper.original_filename if q.paper else "",
                ]
            ).lower()
            if search_lower not in haystack:
                continue
        results.append(serialize_question(q))
    return results


@router.get("/questions/duplicates", response_model=list[DuplicatePairOut])
def detect_duplicate_questions(
    include_approved_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher", "HOD")),
):
    query = db.query(ExtractedQuestion).options(
        joinedload(ExtractedQuestion.paper),
        joinedload(ExtractedQuestion.school),
        joinedload(ExtractedQuestion.submitter),
        joinedload(ExtractedQuestion.reviewer),
    )

    if current_user.role != "Platform Admin":
        if current_user.school_id is None:
            return []
        query = query.filter(ExtractedQuestion.school_id == current_user.school_id)

    if include_approved_only:
        query = query.filter(ExtractedQuestion.status == "Approved")

    questions = query.order_by(ExtractedQuestion.id.asc()).limit(250).all()

    reviews = db.query(QuestionDuplicateReview).options(
        joinedload(QuestionDuplicateReview.classifier)
    )
    if current_user.role != "Platform Admin":
        reviews = reviews.filter(QuestionDuplicateReview.school_id == current_user.school_id)
    review_map = {
        (min(r.question_a_id, r.question_b_id), max(r.question_a_id, r.question_b_id)): r
        for r in reviews.all()
    }

    pairs: list[DuplicatePairOut] = []
    for i in range(len(questions)):
        qa = questions[i]
        for j in range(i + 1, len(questions)):
            qb = questions[j]
            if qa.school_id != qb.school_id:
                continue
            score, match_type = compute_question_similarity(qa.question_text, qb.question_text)
            if match_type is None:
                continue
            key = (min(qa.id, qb.id), max(qa.id, qb.id))
            existing = review_map.get(key)
            pairs.append(
                DuplicatePairOut(
                    question_a=serialize_question(qa),
                    question_b=serialize_question(qb),
                    similarity_score=round(score * 100, 1),
                    match_type=match_type,
                    classification=existing.classification if existing else None,
                    notes=existing.notes if existing else None,
                    classified_by_name=existing.classifier.name if existing and existing.classifier else None,
                    classified_at=existing.classified_at if existing else None,
                )
            )

    pairs.sort(key=lambda p: (0 if p.match_type == "Exact" else 1, -p.similarity_score))
    return pairs


@router.post("/questions/duplicates/classify", response_model=DuplicatePairOut)
def classify_duplicate_pair(
    payload: DuplicateClassifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "Teacher", "HOD")),
):
    if payload.question_a_id == payload.question_b_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Duplicate pair must contain two different questions.",
        )

    id_a, id_b = sorted([payload.question_a_id, payload.question_b_id])
    qa = _load_question(db, id_a)
    qb = _load_question(db, id_b)
    if qa is None or qb is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or both questions not found.")

    ensure_school_access(current_user, qa.school_id)
    ensure_school_access(current_user, qb.school_id)

    score, match_type = compute_question_similarity(qa.question_text, qb.question_text)
    resolved_match = match_type or "Similar"
    now = datetime.now(timezone.utc)

    existing = (
        db.query(QuestionDuplicateReview)
        .filter(
            QuestionDuplicateReview.question_a_id == id_a,
            QuestionDuplicateReview.question_b_id == id_b,
        )
        .first()
    )
    if existing is None:
        existing = QuestionDuplicateReview(
            school_id=qa.school_id,
            question_a_id=id_a,
            question_b_id=id_b,
            similarity_score=round(score * 100, 1),
            match_type=resolved_match,
            classification=payload.classification,
            notes=payload.notes.strip() if payload.notes else None,
            classified_by=current_user.id,
            classified_at=now,
        )
        db.add(existing)
    else:
        existing.similarity_score = round(score * 100, 1)
        existing.match_type = resolved_match
        existing.classification = payload.classification
        existing.notes = payload.notes.strip() if payload.notes else None
        existing.classified_by = current_user.id
        existing.classified_at = now

    db.commit()
    db.refresh(existing)

    record_activity(
        db,
        actor=current_user,
        action="DUPLICATE_CLASSIFIED",
        details=(
            f"Classified {qa.question_number} (#{qa.id}) vs {qb.question_number} (#{qb.id}) "
            f"as '{payload.classification}' (no questions deleted or merged)."
        ),
        school_id=qa.school_id,
    )

    return DuplicatePairOut(
        question_a=serialize_question(qa),
        question_b=serialize_question(qb),
        similarity_score=existing.similarity_score,
        match_type=existing.match_type,
        classification=existing.classification,
        notes=existing.notes,
        classified_by_name=current_user.name,
        classified_at=existing.classified_at,
    )
