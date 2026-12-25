import json
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    Blueprint,
    ExtractedQuestion,
    GeneratedCustomQuestion,
    GeneratedPaperItem,
    GeneratedPaperSection,
    GeneratedQuestionPaper,
    PaperApprovalHistory,
    PaperGenerationHistory,
    QuestionPaper,
    SchoolSharingPolicy,
    Syllabus,
    SyllabusUnit,
    SystemNotification,
    User,
)
from app.routes.questions import serialize_question
from app.schemas import (
    GeneratedPaperCreateRequest,
    GeneratedPaperSectionIn,
)
from app.services.activity_service import record_activity
from app.services.ai_question_generator import (
    AIProviderUnavailableError,
    generate_paper_from_previous_papers_ai,
    generate_paper_questions_ai,
    get_ai_provider_status,
    regenerate_single_question_ai,
)
from app.services.auth_service import ensure_school_access, require_roles
from app.services.group_validation import resolve_and_validate_class_group_subject
from app.services.paper_exporter import (
    export_paper_to_docx,
    export_paper_to_images,
    export_paper_to_pdf,
)
from app.services.paper_generator import (
    DEFAULT_INSTRUCTIONS,
    validate_generated_paper,
)
from app.services.syllabus_extractor import json_to_topics

router = APIRouter(prefix="/api/generated-papers", tags=["Generated Question Papers"])

VALID_MODES = {"question_bank", "ai_syllabus", "manual", "previous_papers"}
CUSTOM_MODES = {"ai_syllabus", "manual", "previous_papers"}
LOCKED_STATUSES = {"Pending HOD Approval", "Approved"}
VALID_HOD_DECISIONS = {"Approved", "Rejected", "Returned for Correction"}


class CustomQuestionIn(BaseModel):
    section_index: Optional[int] = None
    section_id: Optional[int] = None
    question_text: str = Field(..., min_length=2)
    or_alternative_text: Optional[str] = None
    options: list[dict] = []
    subquestions: list[dict] = []
    marks: int = Field(default=1, ge=1, le=50)
    question_type: str = Field(default="Short Answer", max_length=60)
    difficulty: str = Field(default="Medium", max_length=30)
    unit_name: Optional[str] = Field(default=None, max_length=200)
    chapter_name: Optional[str] = Field(default=None, max_length=200)
    topic_name: Optional[str] = Field(default=None, max_length=200)


class CustomQuestionUpdateIn(BaseModel):
    question_text: Optional[str] = Field(default=None, min_length=2)
    or_alternative_text: Optional[str] = None
    options: Optional[list[dict]] = None
    subquestions: Optional[list[dict]] = None
    marks: Optional[int] = Field(default=None, ge=1, le=50)
    question_type: Optional[str] = Field(default=None, max_length=60)
    difficulty: Optional[str] = Field(default=None, max_length=30)
    unit_name: Optional[str] = Field(default=None, max_length=200)
    chapter_name: Optional[str] = Field(default=None, max_length=200)
    topic_name: Optional[str] = Field(default=None, max_length=200)


class ReorderCustomQuestionsIn(BaseModel):
    ordered_question_ids: list[int] = Field(..., min_length=1)


class FlexiblePaperSectionIn(BaseModel):
    section_name: str = Field(..., min_length=1, max_length=120)
    question_type: str = Field(..., min_length=2, max_length=60)
    num_questions: int = Field(..., ge=1, le=100)
    marks_per_question: int = Field(..., ge=1, le=50)
    allow_internal_or: bool = False
    allow_duplicates: bool = False
    items: list[dict] = []
    custom_questions: list[CustomQuestionIn] = []


class FlexiblePaperCreateRequest(BaseModel):
    board_name: str = Field(..., min_length=3, max_length=150)
    class_name: str = Field(..., min_length=2, max_length=50)
    group_id: Optional[int] = None
    subject_id: Optional[int] = None
    medium: str = Field(..., min_length=2, max_length=50)
    subject: str = Field(..., min_length=2, max_length=100)
    exam_name: str = Field(..., min_length=2, max_length=200)
    paper_heading: Optional[str] = Field(default=None, max_length=250)
    school_name_heading: Optional[str] = Field(default=None, max_length=200)
    academic_year: str = Field(..., min_length=4, max_length=20)
    exam_date: Optional[str] = Field(default=None, max_length=30)
    duration: str = Field(..., min_length=1, max_length=60)
    max_marks: int = Field(..., ge=1)
    instructions: Optional[str] = None
    generation_mode: str = Field(default="question_bank")
    syllabus_id: Optional[int] = None
    blueprint_id: Optional[int] = None
    include_shared_bank: bool = False
    sections: list[FlexiblePaperSectionIn] = Field(..., min_length=1)


class FlexiblePaperUpdateRequest(BaseModel):
    exam_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    paper_heading: Optional[str] = Field(default=None, min_length=2, max_length=250)
    school_name_heading: Optional[str] = Field(default=None, min_length=2, max_length=200)
    exam_date: Optional[str] = Field(default=None, max_length=30)
    duration: Optional[str] = Field(default=None, min_length=1, max_length=60)
    max_marks: Optional[int] = Field(default=None, ge=1)
    instructions: Optional[str] = None
    syllabus_id: Optional[int] = None
    blueprint_id: Optional[int] = None
    include_shared_bank: bool = False
    sections: Optional[list[FlexiblePaperSectionIn]] = None


class AIGeneratePaperRequest(BaseModel):
    board_name: str = Field(..., min_length=3, max_length=150)
    class_name: str = Field(..., min_length=2, max_length=50)
    group_id: Optional[int] = None
    subject_id: Optional[int] = None
    medium: str = Field(..., min_length=2, max_length=50)
    subject: str = Field(..., min_length=2, max_length=100)
    exam_name: str = Field(..., min_length=2, max_length=200)
    paper_heading: Optional[str] = Field(default=None, max_length=250)
    school_name_heading: Optional[str] = Field(default=None, max_length=200)
    academic_year: str = Field(..., min_length=4, max_length=20)
    exam_date: Optional[str] = Field(default=None, max_length=30)
    duration: str = Field(..., min_length=1, max_length=60)
    max_marks: int = Field(..., ge=1)
    instructions: Optional[str] = None
    syllabus_id: int
    blueprint_id: Optional[int] = None
    difficulty_distribution: Optional[dict] = None
    unit_weightage: Optional[list[dict]] = None
    chapter_weightage: Optional[list[dict]] = None
    sections: list[FlexiblePaperSectionIn] = Field(..., min_length=1)


class PreviousPaperGenerateRequest(BaseModel):
    board_name: str = Field(..., min_length=3, max_length=150)
    class_name: str = Field(..., min_length=2, max_length=50)
    group_id: Optional[int] = None
    subject_id: Optional[int] = None
    medium: str = Field(..., min_length=2, max_length=50)
    subject: str = Field(..., min_length=2, max_length=100)
    exam_name: str = Field(..., min_length=2, max_length=200)
    paper_heading: Optional[str] = Field(default=None, max_length=250)
    school_name_heading: Optional[str] = Field(default=None, max_length=200)
    academic_year: str = Field(..., min_length=4, max_length=20)
    exam_date: Optional[str] = Field(default=None, max_length=30)
    duration: str = Field(..., min_length=1, max_length=60)
    max_marks: int = Field(..., ge=1)
    instructions: Optional[str] = None
    syllabus_id: int
    blueprint_id: int
    previous_paper_ids: list[int] = Field(..., min_length=1)


class HodPaperDecisionRequest(BaseModel):
    decision: str = Field(..., min_length=3, max_length=40)
    comment: Optional[str] = Field(default=None, max_length=2000)


def _ensure_paper_editable(paper: GeneratedQuestionPaper) -> None:
    if (paper.paper_status or "Draft") in LOCKED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"This question paper is locked because its status is '{paper.paper_status}'. "
                "Submitted or approved papers cannot be edited directly unless returned for correction by the HOD."
            ),
        )


def _notify_user(
    db: Session,
    recipient_id: int,
    title: str,
    message: str,
    reference_id: Optional[int] = None,
    notification_type: str = "Paper Approval",
) -> None:
    db.add(
        SystemNotification(
            recipient_id=recipient_id,
            title=title[:200],
            message=message,
            notification_type=notification_type,
            reference_type="generated_question_paper",
            reference_id=reference_id,
            is_read=False,
        )
    )


def _notify_school_hods(
    db: Session,
    school_id: int,
    title: str,
    message: str,
    reference_id: Optional[int] = None,
) -> None:
    hods = (
        db.query(User)
        .filter(User.school_id == school_id, User.role == "HOD")
        .all()
    )
    for hod in hods:
        _notify_user(db, hod.id, title, message, reference_id=reference_id)


def _build_previous_papers_summary(
    db: Session,
    previous_paper_ids: list[int],
    school_id: int,
    class_name: str,
    subject: str,
    group_id: Optional[int],
) -> tuple[list[QuestionPaper], str]:
    unique_ids = list(dict.fromkeys(int(pid) for pid in previous_paper_ids))
    papers = (
        db.query(QuestionPaper)
        .options(joinedload(QuestionPaper.extracted_questions))
        .filter(QuestionPaper.id.in_(unique_ids))
        .all()
    )
    if len(papers) != len(unique_ids):
        raise HTTPException(
            status_code=404,
            detail="One or more selected previous question papers were not found.",
        )

    summary_blocks: list[str] = []
    for p in papers:
        if p.school_id != school_id:
            raise HTTPException(
                status_code=403,
                detail=f"Access denied: previous paper '{p.original_filename}' belongs to another school.",
            )
        if p.class_name.strip().lower() != class_name.strip().lower():
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Class mismatch: '{p.original_filename}' is {p.class_name}, "
                    f"cannot be used to generate a {class_name} paper."
                ),
            )
        if p.subject.strip().lower() != subject.strip().lower():
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Subject mismatch: '{p.original_filename}' is {p.subject}, "
                    f"cannot be used to generate a {subject} paper."
                ),
            )
        if class_name.strip() == "Class 12" and group_id is not None and p.group_id is not None and p.group_id != group_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Group mismatch: '{p.original_filename}' belongs to a different Class 12 group."
                ),
            )

        q_lines: list[str] = []
        for idx, q in enumerate(sorted(p.extracted_questions or [], key=lambda x: x.order_index or 0)[:40], start=1):
            marks_txt = f"[{q.marks}M]" if q.marks is not None else ""
            or_txt = " (with OR choice)" if q.has_or_alternative else ""
            q_lines.append(
                f"  Q{idx} ({q.question_type or 'General'} {marks_txt}{or_txt}): {(q.question_text or '')[:220]}"
            )
        raw_excerpt = (p.raw_extracted_text or "").strip()[:1800]
        block = [
            f"Paper: {p.original_filename} | {p.class_name} | {p.subject} | {p.examination_type} ({p.academic_year})",
        ]
        if q_lines:
            block.append("Extracted Questions Pattern:\n" + "\n".join(q_lines))
        elif raw_excerpt:
            block.append("Extracted Text Excerpt:\n" + raw_excerpt)
        else:
            block.append("(No OCR text extracted yet; use paper metadata pattern only.)")
        summary_blocks.append("\n".join(block))

    return papers, "\n\n---\n\n".join(summary_blocks)


def _record_history(
    db: Session,
    paper_id: Optional[int],
    school_id: int,
    actor_id: int,
    mode: str,
    action: str,
    details: str,
) -> None:
    db.add(
        PaperGenerationHistory(
            generated_paper_id=paper_id,
            school_id=school_id,
            actor_id=actor_id,
            mode=mode,
            action=action,
            details=details,
        )
    )


def _load_syllabus_dict(db: Session, syllabus_id: int, user: User) -> dict:
    syl = (
        db.query(Syllabus)
        .options(joinedload(Syllabus.units).joinedload(SyllabusUnit.chapters))
        .filter(Syllabus.id == syllabus_id)
        .first()
    )
    if syl is None:
        raise HTTPException(status_code=404, detail="Selected syllabus not found.")
    ensure_school_access(user, syl.school_id)
    return {
        "id": syl.id,
        "title": syl.title,
        "board_name": syl.board_name,
        "class_name": syl.class_name,
        "medium": syl.medium,
        "subject": syl.subject,
        "academic_year": syl.academic_year,
        "raw_text": syl.raw_text or "",
        "units": [
            {
                "unit_number": u.unit_number,
                "unit_name": u.unit_name,
                "chapters": [
                    {
                        "chapter_number": c.chapter_number,
                        "chapter_name": c.chapter_name,
                        "topics": json_to_topics(c.topics_json),
                    }
                    for c in u.chapters
                ],
            }
            for u in syl.units
        ],
    }


def _load_generated_paper(db: Session, paper_id: int) -> GeneratedQuestionPaper | None:
    return (
        db.query(GeneratedQuestionPaper)
        .options(
            joinedload(GeneratedQuestionPaper.school),
            joinedload(GeneratedQuestionPaper.creator),
            joinedload(GeneratedQuestionPaper.submitter),
            joinedload(GeneratedQuestionPaper.hod_reviewer),
            joinedload(GeneratedQuestionPaper.sections).joinedload(
                GeneratedPaperSection.custom_questions
            ),
            joinedload(GeneratedQuestionPaper.sections)
            .joinedload(GeneratedPaperSection.items)
            .joinedload(GeneratedPaperItem.question)
            .joinedload(ExtractedQuestion.paper),
            joinedload(GeneratedQuestionPaper.sections)
            .joinedload(GeneratedPaperSection.items)
            .joinedload(GeneratedPaperItem.question)
            .joinedload(ExtractedQuestion.school),
            joinedload(GeneratedQuestionPaper.sections)
            .joinedload(GeneratedPaperSection.items)
            .joinedload(GeneratedPaperItem.question)
            .joinedload(ExtractedQuestion.reviewer),
            joinedload(GeneratedQuestionPaper.sections)
            .joinedload(GeneratedPaperSection.items)
            .joinedload(GeneratedPaperItem.or_question)
            .joinedload(ExtractedQuestion.paper),
            joinedload(GeneratedQuestionPaper.sections)
            .joinedload(GeneratedPaperSection.items)
            .joinedload(GeneratedPaperItem.or_question)
            .joinedload(ExtractedQuestion.school),
            joinedload(GeneratedQuestionPaper.sections)
            .joinedload(GeneratedPaperSection.items)
            .joinedload(GeneratedPaperItem.or_question)
            .joinedload(ExtractedQuestion.reviewer),
        )
        .filter(GeneratedQuestionPaper.id == paper_id)
        .first()
    )


def _allowed_bank_schools(db: Session, user: User, include_shared: bool) -> set[int] | None:
    if user.role == "Platform Admin":
        return None
    if user.school_id is None:
        return set()
    allowed = {user.school_id}
    if include_shared:
        own_policy = (
            db.query(SchoolSharingPolicy)
            .filter(SchoolSharingPolicy.school_id == user.school_id)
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


def _safe_json_list(raw: Optional[str]) -> list:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _resequence_custom_questions(db: Session, paper_id: int) -> None:
    sections = (
        db.query(GeneratedPaperSection)
        .filter(GeneratedPaperSection.generated_paper_id == paper_id)
        .order_by(GeneratedPaperSection.section_order.asc(), GeneratedPaperSection.id.asc())
        .all()
    )
    seq = 1
    for sec in sections:
        cqs = (
            db.query(GeneratedCustomQuestion)
            .filter(GeneratedCustomQuestion.section_id == sec.id)
            .order_by(GeneratedCustomQuestion.sequential_number.asc(), GeneratedCustomQuestion.id.asc())
            .all()
        )
        for cq in cqs:
            cq.sequential_number = seq
            seq += 1
    db.flush()


def _attach_sections(
    db: Session,
    paper: GeneratedQuestionPaper,
    sections_in: list[FlexiblePaperSectionIn],
    user: User,
    include_shared: bool,
) -> None:
    is_custom = paper.generation_mode in CUSTOM_MODES
    allowed_schools = _allowed_bank_schools(db, user, include_shared) if not is_custom else None
    seq_counter = 1

    db.query(GeneratedCustomQuestion).filter(
        GeneratedCustomQuestion.generated_paper_id == paper.id
    ).delete(synchronize_session=False)
    db.query(GeneratedPaperItem).filter(
        GeneratedPaperItem.generated_paper_id == paper.id
    ).delete(synchronize_session=False)
    db.query(GeneratedPaperSection).filter(
        GeneratedPaperSection.generated_paper_id == paper.id
    ).delete(synchronize_session=False)
    db.flush()

    for s_idx, sec_in in enumerate(sections_in, start=1):
        section_total = sec_in.num_questions * sec_in.marks_per_question
        sec_obj = GeneratedPaperSection(
            generated_paper_id=paper.id,
            section_order=s_idx,
            section_name=sec_in.section_name.strip(),
            question_type=sec_in.question_type.strip(),
            num_questions=sec_in.num_questions,
            marks_per_question=sec_in.marks_per_question,
            allow_internal_or=sec_in.allow_internal_or,
            allow_duplicates=sec_in.allow_duplicates,
            section_total_marks=section_total,
        )
        db.add(sec_obj)
        db.flush()

        if is_custom:
            source_mode = "ai" if paper.generation_mode in {"ai_syllabus", "previous_papers"} else "manual"
            for cq_in in sec_in.custom_questions:
                db.add(
                    GeneratedCustomQuestion(
                        generated_paper_id=paper.id,
                        section_id=sec_obj.id,
                        sequential_number=seq_counter,
                        question_text=cq_in.question_text.strip(),
                        or_alternative_text=(cq_in.or_alternative_text or "").strip() or None,
                        options_json=json.dumps(cq_in.options or [], ensure_ascii=False),
                        subquestions_json=json.dumps(cq_in.subquestions or [], ensure_ascii=False),
                        marks=cq_in.marks or sec_in.marks_per_question,
                        question_type=(cq_in.question_type or sec_in.question_type).strip(),
                        difficulty=(cq_in.difficulty or "Medium").strip(),
                        unit_name=(cq_in.unit_name or "").strip() or None,
                        chapter_name=(cq_in.chapter_name or "").strip() or None,
                        topic_name=(cq_in.topic_name or "").strip() or None,
                        source_mode=source_mode,
                    )
                )
                seq_counter += 1
        else:
            for item_in in sec_in.items:
                qid = item_in.get("question_id")
                or_qid = item_in.get("or_question_id")
                q = db.query(ExtractedQuestion).filter(ExtractedQuestion.id == qid).first()
                if q is None:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Selected question #{qid} was not found.",
                    )
                if q.status != "Approved":
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Question #{q.id} ({q.question_number}) is not HOD-approved. "
                            "Only approved questions can be added to a new question paper."
                        ),
                    )
                if allowed_schools is not None and q.school_id not in allowed_schools:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Access denied: question #{q.id} belongs to another school.",
                    )

                or_q = None
                if or_qid is not None:
                    or_q = db.query(ExtractedQuestion).filter(ExtractedQuestion.id == or_qid).first()
                    if or_q is None:
                        raise HTTPException(
                            status_code=404,
                            detail=f"OR alternative question #{or_qid} was not found.",
                        )
                    if or_q.status != "Approved":
                        raise HTTPException(
                            status_code=400,
                            detail=f"OR alternative question #{or_q.id} is not HOD-approved.",
                        )
                    if allowed_schools is not None and or_q.school_id not in allowed_schools:
                        raise HTTPException(
                            status_code=403,
                            detail=f"Access denied: OR question #{or_q.id} belongs to another school.",
                        )

                db.add(
                    GeneratedPaperItem(
                        generated_paper_id=paper.id,
                        section_id=sec_obj.id,
                        question_id=q.id,
                        or_question_id=or_q.id if or_q else None,
                        sequential_number=seq_counter,
                        marks=sec_in.marks_per_question,
                    )
                )
                seq_counter += 1


def _serialize_custom_q(cq: GeneratedCustomQuestion) -> dict:
    return {
        "id": cq.id,
        "section_id": cq.section_id,
        "sequential_number": cq.sequential_number,
        "question_text": cq.question_text,
        "or_alternative_text": cq.or_alternative_text,
        "options": _safe_json_list(cq.options_json),
        "subquestions": _safe_json_list(cq.subquestions_json),
        "marks": cq.marks,
        "question_type": cq.question_type,
        "difficulty": cq.difficulty,
        "unit_name": cq.unit_name,
        "chapter_name": cq.chapter_name,
        "topic_name": cq.topic_name,
        "source_mode": cq.source_mode,
        "updated_at": cq.updated_at,
    }


def _serialize_approval_history(db: Session, paper_id: int) -> list[dict]:
    rows = (
        db.query(PaperApprovalHistory)
        .options(joinedload(PaperApprovalHistory.actor))
        .filter(PaperApprovalHistory.generated_paper_id == paper_id)
        .order_by(PaperApprovalHistory.created_at.desc(), PaperApprovalHistory.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "decision": r.decision,
            "comment": r.comment,
            "actor_role": r.actor_role,
            "actor_name": r.actor.name if r.actor else "Unknown User",
            "created_at": r.created_at,
        }
        for r in rows
    ]


def _serialize_detail(paper: GeneratedQuestionPaper, db: Optional[Session] = None) -> dict:
    validation = validate_generated_paper(paper)
    sections_out = []
    for sec in paper.sections:
        items_out = [
            {
                "id": item.id,
                "sequential_number": item.sequential_number,
                "marks": item.marks,
                "question": serialize_question(item.question).model_dump() if item.question else None,
                "or_question": serialize_question(item.or_question).model_dump()
                if item.or_question is not None
                else None,
            }
            for item in sec.items
        ]
        custom_out = [_serialize_custom_q(cq) for cq in sec.custom_questions]
        sections_out.append(
            {
                "id": sec.id,
                "section_order": sec.section_order,
                "section_name": sec.section_name,
                "question_type": sec.question_type,
                "num_questions": sec.num_questions,
                "marks_per_question": sec.marks_per_question,
                "allow_internal_or": bool(sec.allow_internal_or),
                "allow_duplicates": bool(sec.allow_duplicates),
                "section_total_marks": sec.section_total_marks,
                "items": items_out,
                "custom_questions": custom_out,
            }
        )

    approval_history = _serialize_approval_history(db, paper.id) if db is not None else []
    prev_ids = _safe_json_list(paper.source_previous_paper_ids_json)

    return {
        "id": paper.id,
        "school_id": paper.school_id,
        "school_name": paper.school.school_name if paper.school else "Unknown School",
        "created_by_name": paper.creator.name if paper.creator else "Unknown User",
        "board_name": paper.board_name,
        "class_name": paper.class_name,
        "group_id": paper.group_id,
        "group_name": paper.group_name,
        "subject_id": paper.subject_id,
        "medium": paper.medium,
        "subject": paper.subject,
        "exam_name": paper.exam_name,
        "paper_heading": paper.paper_heading,
        "school_name_heading": paper.school_name_heading,
        "academic_year": paper.academic_year,
        "exam_date": paper.exam_date,
        "duration": paper.duration,
        "max_marks": paper.max_marks,
        "instructions": paper.instructions or DEFAULT_INSTRUCTIONS,
        "generation_mode": paper.generation_mode or "question_bank",
        "source_previous_paper_ids": prev_ids,
        "syllabus_id": paper.syllabus_id,
        "blueprint_id": paper.blueprint_id,
        "paper_status": paper.paper_status or "Draft",
        "submitted_by_name": paper.submitter.name if paper.submitter else None,
        "submitted_at": paper.submitted_at,
        "hod_decision_by_name": paper.hod_reviewer.name if paper.hod_reviewer else None,
        "hod_decision_at": paper.hod_decision_at,
        "hod_comment": paper.hod_comment,
        "approval_history": approval_history,
        "is_locked": (paper.paper_status or "Draft") in LOCKED_STATUSES,
        "ai_provider": paper.ai_provider,
        "calculated_total_marks": validation.selected_total_marks,
        "marks_valid": validation.valid,
        "sections": sections_out,
        "validation": validation.model_dump(),
        "created_at": paper.created_at,
        "updated_at": paper.updated_at,
    }


def _safe_export_filename(paper: GeneratedQuestionPaper, ext: str) -> str:
    raw = f"{paper.class_name}_{paper.subject}_{paper.exam_name}".replace(" ", "_")
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", raw).strip("_")[:100]
    return f"{cleaned or f'paper_{paper.id}'}.{ext}"


def _sync_validation_cache(db: Session, paper_id: int) -> dict:
    db.expire_all()
    loaded = _load_generated_paper(db, paper_id)
    validation = validate_generated_paper(loaded)
    loaded.calculated_total_marks = validation.selected_total_marks
    loaded.marks_valid = validation.valid
    loaded.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _serialize_detail(loaded, db)


@router.get("/ai-status")
def ai_status(
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    return get_ai_provider_status()


@router.get("")
def list_generated_papers(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    query = db.query(GeneratedQuestionPaper).options(
        joinedload(GeneratedQuestionPaper.school),
        joinedload(GeneratedQuestionPaper.creator),
        joinedload(GeneratedQuestionPaper.sections),
        joinedload(GeneratedQuestionPaper.items),
        joinedload(GeneratedQuestionPaper.custom_questions),
    )

    if current_user.role != "Platform Admin":
        if current_user.school_id is None:
            return []
        query = query.filter(GeneratedQuestionPaper.school_id == current_user.school_id)

    papers = query.order_by(GeneratedQuestionPaper.updated_at.desc(), GeneratedQuestionPaper.id.desc()).all()
    return [
        {
            "id": p.id,
            "school_id": p.school_id,
            "school_name": p.school.school_name if p.school else "Unknown School",
            "created_by_name": p.creator.name if p.creator else "Unknown User",
            "board_name": p.board_name,
            "class_name": p.class_name,
            "group_id": p.group_id,
            "group_name": p.group_name,
            "subject_id": p.subject_id,
            "medium": p.medium,
            "subject": p.subject,
            "exam_name": p.exam_name,
            "paper_heading": p.paper_heading,
            "academic_year": p.academic_year,
            "exam_date": p.exam_date,
            "duration": p.duration,
            "max_marks": p.max_marks,
            "generation_mode": p.generation_mode or "question_bank",
            "source_previous_paper_ids": _safe_json_list(p.source_previous_paper_ids_json),
            "paper_status": p.paper_status or "Draft",
            "submitted_at": p.submitted_at,
            "hod_decision_at": p.hod_decision_at,
            "hod_comment": p.hod_comment,
            "is_locked": (p.paper_status or "Draft") in LOCKED_STATUSES,
            "ai_provider": p.ai_provider,
            "calculated_total_marks": p.calculated_total_marks,
            "marks_valid": bool(p.marks_valid),
            "section_count": len(p.sections),
            "question_count": (
                len(p.custom_questions)
                if (p.generation_mode or "question_bank") in CUSTOM_MODES
                else len(p.items)
            ),
            "created_at": p.created_at,
            "updated_at": p.updated_at,
        }
        for p in papers
    ]


@router.post("/generate-ai", status_code=status.HTTP_201_CREATED)
def generate_paper_with_ai(
    payload: AIGeneratePaperRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    if current_user.school_id is None:
        raise HTTPException(status_code=400, detail="Teacher account must belong to a school.")

    # Fail loudly and honestly with 503 if no AI API key is configured
    ai_info = get_ai_provider_status()
    if not ai_info["configured"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=ai_info["message"],
        )

    syl_dict = _load_syllabus_dict(db, payload.syllabus_id, current_user)
    resolved_gid, resolved_gname, resolved_sid, resolved_subject = (
        resolve_and_validate_class_group_subject(
            db=db,
            school_id=current_user.school_id,
            class_name=payload.class_name,
            subject_name=payload.subject,
            group_id=payload.group_id,
            subject_id=payload.subject_id,
            require_group_for_class_12=(payload.class_name.strip() == "Class 12"),
        )
    )
    if resolved_gname:
        syl_dict["group_name"] = resolved_gname
    unit_w = payload.unit_weightage
    chap_w = payload.chapter_weightage
    diff_d = payload.difficulty_distribution
    effective_sections = [s.model_dump() for s in payload.sections]
    effective_max_marks = payload.max_marks
    effective_duration = payload.duration.strip()
    effective_instructions = (
        payload.instructions.strip() if payload.instructions else DEFAULT_INSTRUCTIONS
    )

    if payload.blueprint_id is not None:
        bp = (
            db.query(Blueprint)
            .options(joinedload(Blueprint.sections))
            .filter(Blueprint.id == payload.blueprint_id)
            .first()
        )
        if bp is None:
            raise HTTPException(status_code=404, detail="Selected blueprint not found.")
        ensure_school_access(current_user, bp.school_id)
        # Saved blueprint is the authoritative master structure — never duplicated!
        if bp.sections:
            effective_sections = [
                {
                    "section_name": s.section_name,
                    "question_type": s.question_type,
                    "num_questions": s.num_questions,
                    "marks_per_question": s.marks_per_question,
                    "allow_internal_or": bool(s.allow_internal_or),
                    "allow_duplicates": bool(s.allow_duplicates),
                }
                for s in bp.sections
            ]
        effective_max_marks = bp.max_marks
        effective_duration = bp.duration or effective_duration
        if bp.instructions and bp.instructions.strip():
            effective_instructions = bp.instructions.strip()
        if bp.unit_weightage_json:
            unit_w = _safe_json_list(bp.unit_weightage_json)
        if bp.chapter_weightage_json:
            chap_w = _safe_json_list(bp.chapter_weightage_json)
        if bp.difficulty_distribution_json:
            try:
                diff_d = json.loads(bp.difficulty_distribution_json)
            except Exception:
                pass

    try:
        generated_sections, provider_label = generate_paper_questions_ai(
            syllabus_dict=syl_dict,
            sections=effective_sections,
            difficulty_distribution=diff_d,
            unit_weightage=unit_w,
            chapter_weightage=chap_w,
            max_marks=effective_max_marks,
        )
    except AIProviderUnavailableError as exc:
        raise HTTPException(
            status_code=getattr(exc, "status_code", status.HTTP_503_SERVICE_UNAVAILABLE),
            detail=str(exc),
        ) from exc

    school_heading = (
        payload.school_name_heading.strip()
        if payload.school_name_heading and payload.school_name_heading.strip()
        else (current_user.school.school_name if current_user.school else "School")
    )
    paper_heading = (
        payload.paper_heading.strip()
        if payload.paper_heading and payload.paper_heading.strip()
        else payload.exam_name.strip()
    )

    now = datetime.now(timezone.utc)
    paper = GeneratedQuestionPaper(
        school_id=current_user.school_id,
        created_by=current_user.id,
        board_name=payload.board_name.strip(),
        class_name=payload.class_name.strip(),
        group_id=resolved_gid,
        group_name=resolved_gname,
        subject_id=resolved_sid,
        medium=payload.medium.strip(),
        subject=resolved_subject,
        exam_name=payload.exam_name.strip(),
        paper_heading=paper_heading,
        school_name_heading=school_heading,
        academic_year=payload.academic_year.strip(),
        exam_date=payload.exam_date.strip() if payload.exam_date else None,
        duration=effective_duration,
        max_marks=effective_max_marks,
        instructions=effective_instructions,
        generation_mode="ai_syllabus",
        syllabus_id=payload.syllabus_id,
        blueprint_id=payload.blueprint_id,
        paper_status="Draft",
        ai_provider=provider_label,
        created_at=now,
        updated_at=now,
    )
    db.add(paper)
    db.flush()

    ai_by_idx = {int(s.get("section_index", i)): s.get("questions", []) for i, s in enumerate(generated_sections, start=1)}
    seq = 1
    for s_idx, sec_in in enumerate(effective_sections, start=1):
        sec_obj = GeneratedPaperSection(
            generated_paper_id=paper.id,
            section_order=s_idx,
            section_name=sec_in["section_name"].strip(),
            question_type=sec_in["question_type"].strip(),
            num_questions=int(sec_in["num_questions"]),
            marks_per_question=int(sec_in["marks_per_question"]),
            allow_internal_or=bool(sec_in.get("allow_internal_or", False)),
            allow_duplicates=bool(sec_in.get("allow_duplicates", False)),
            section_total_marks=int(sec_in["num_questions"]) * int(sec_in["marks_per_question"]),
        )
        db.add(sec_obj)
        db.flush()

        q_list = ai_by_idx.get(s_idx, [])
        for q_raw in q_list:
            q_text = str(q_raw.get("question_text", "")).strip()
            if not q_text:
                continue
            or_txt = q_raw.get("or_alternative_text")
            or_clean = str(or_txt).strip() if (or_txt and sec_in.get("allow_internal_or", False)) else None
            db.add(
                GeneratedCustomQuestion(
                    generated_paper_id=paper.id,
                    section_id=sec_obj.id,
                    sequential_number=seq,
                    question_text=q_text,
                    or_alternative_text=or_clean,
                    options_json=json.dumps(q_raw.get("options") or [], ensure_ascii=False),
                    subquestions_json="[]",
                    marks=int(sec_in["marks_per_question"]),
                    question_type=sec_in["question_type"].strip(),
                    difficulty=str(q_raw.get("difficulty") or "Medium"),
                    unit_name=q_raw.get("unit_name"),
                    chapter_name=q_raw.get("chapter_name"),
                    topic_name=q_raw.get("topic_name"),
                    source_mode="ai",
                )
            )
            seq += 1

    _record_history(
        db,
        paper_id=paper.id,
        school_id=current_user.school_id,
        actor_id=current_user.id,
        mode="ai_syllabus",
        action="AI_PAPER_GENERATED",
        details=f"Generated AI paper '{paper_heading}' from syllabus #{payload.syllabus_id} using {provider_label}.",
    )
    db.commit()
    return _sync_validation_cache(db, paper.id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_generated_paper(
    payload: FlexiblePaperCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    if current_user.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Teacher account must be assigned to a school to create a question paper.",
        )
    mode = payload.generation_mode.strip()
    if mode not in VALID_MODES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid generation_mode. Allowed: {', '.join(sorted(VALID_MODES))}.",
        )

    if payload.syllabus_id is not None:
        _load_syllabus_dict(db, payload.syllabus_id, current_user)
    if payload.blueprint_id is not None:
        bp = db.query(Blueprint).filter(Blueprint.id == payload.blueprint_id).first()
        if bp is None:
            raise HTTPException(status_code=404, detail="Selected blueprint not found.")
        ensure_school_access(current_user, bp.school_id)

    school_heading = (
        payload.school_name_heading.strip()
        if payload.school_name_heading and payload.school_name_heading.strip()
        else (current_user.school.school_name if current_user.school else "School")
    )
    paper_heading = (
        payload.paper_heading.strip()
        if payload.paper_heading and payload.paper_heading.strip()
        else payload.exam_name.strip()
    )

    resolved_gid, resolved_gname, resolved_sid, resolved_subject = (
        resolve_and_validate_class_group_subject(
            db=db,
            school_id=current_user.school_id,
            class_name=payload.class_name,
            subject_name=payload.subject,
            group_id=payload.group_id,
            subject_id=payload.subject_id,
            require_group_for_class_12=(payload.class_name.strip() == "Class 12"),
        )
    )

    now = datetime.now(timezone.utc)
    paper = GeneratedQuestionPaper(
        school_id=current_user.school_id,
        created_by=current_user.id,
        board_name=payload.board_name.strip(),
        class_name=payload.class_name.strip(),
        group_id=resolved_gid,
        group_name=resolved_gname,
        subject_id=resolved_sid,
        medium=payload.medium.strip(),
        subject=resolved_subject,
        exam_name=payload.exam_name.strip(),
        paper_heading=paper_heading,
        school_name_heading=school_heading,
        academic_year=payload.academic_year.strip(),
        exam_date=payload.exam_date.strip() if payload.exam_date else None,
        duration=payload.duration.strip(),
        max_marks=payload.max_marks,
        instructions=(payload.instructions.strip() if payload.instructions else DEFAULT_INSTRUCTIONS),
        generation_mode=mode,
        syllabus_id=payload.syllabus_id,
        blueprint_id=payload.blueprint_id,
        paper_status="Draft",
        created_at=now,
        updated_at=now,
    )
    db.add(paper)
    db.flush()

    try:
        _attach_sections(db, paper, payload.sections, current_user, payload.include_shared_bank)
        _record_history(
            db,
            paper_id=paper.id,
            school_id=current_user.school_id,
            actor_id=current_user.id,
            mode=mode,
            action="PAPER_CREATED",
            details=f"Created paper '{paper_heading}' ({mode}, max {payload.max_marks} marks).",
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save generated question paper: {exc}",
        ) from exc

    result = _sync_validation_cache(db, paper.id)
    record_activity(
        db,
        actor=current_user,
        action="PAPER_GENERATED",
        details=(
            f"Generated '{result['paper_heading']}' ({mode}, {result['class_name']} {result['subject']}, "
            f"{result['calculated_total_marks']}/{result['max_marks']} marks, valid={result['marks_valid']})."
        ),
        school_id=result["school_id"],
    )
    return result


@router.post("/generate-from-previous-papers", status_code=status.HTTP_201_CREATED)
def generate_paper_from_previous_papers(
    payload: PreviousPaperGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    """
    Option 1: Analyze selected previously uploaded question papers for pattern/style/rigor,
    then generate a completely NEW question paper strictly grounded in the selected syllabus
    and following the selected saved blueprint.
    """
    if current_user.school_id is None:
        raise HTTPException(status_code=400, detail="Teacher account must belong to a school.")

    ai_info = get_ai_provider_status()
    if not ai_info["configured"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=ai_info["message"],
        )

    resolved_gid, resolved_gname, resolved_sid, resolved_subject = (
        resolve_and_validate_class_group_subject(
            db=db,
            school_id=current_user.school_id,
            class_name=payload.class_name,
            subject_name=payload.subject,
            group_id=payload.group_id,
            subject_id=payload.subject_id,
            require_group_for_class_12=(payload.class_name.strip() == "Class 12"),
        )
    )

    prev_papers, prev_summary = _build_previous_papers_summary(
        db=db,
        previous_paper_ids=payload.previous_paper_ids,
        school_id=current_user.school_id,
        class_name=payload.class_name,
        subject=resolved_subject,
        group_id=resolved_gid,
    )

    syl_dict = _load_syllabus_dict(db, payload.syllabus_id, current_user)
    if resolved_gname:
        syl_dict["group_name"] = resolved_gname

    bp = (
        db.query(Blueprint)
        .options(joinedload(Blueprint.sections))
        .filter(Blueprint.id == payload.blueprint_id)
        .first()
    )
    if bp is None:
        raise HTTPException(status_code=404, detail="Selected blueprint not found.")
    ensure_school_access(current_user, bp.school_id)
    if not bp.sections:
        raise HTTPException(status_code=400, detail="Selected blueprint has no configured sections.")

    effective_sections = [
        {
            "section_name": s.section_name,
            "question_type": s.question_type,
            "num_questions": s.num_questions,
            "marks_per_question": s.marks_per_question,
            "allow_internal_or": bool(s.allow_internal_or),
            "allow_duplicates": bool(s.allow_duplicates),
        }
        for s in bp.sections
    ]
    effective_max_marks = bp.max_marks
    effective_duration = bp.duration or payload.duration.strip()
    effective_instructions = (
        bp.instructions.strip()
        if bp.instructions and bp.instructions.strip()
        else (payload.instructions.strip() if payload.instructions else DEFAULT_INSTRUCTIONS)
    )
    unit_w = _safe_json_list(bp.unit_weightage_json) if bp.unit_weightage_json else None
    chap_w = _safe_json_list(bp.chapter_weightage_json) if bp.chapter_weightage_json else None
    diff_d = None
    if bp.difficulty_distribution_json:
        try:
            diff_d = json.loads(bp.difficulty_distribution_json)
        except Exception:
            diff_d = None

    try:
        generated_sections, provider_label = generate_paper_from_previous_papers_ai(
            previous_papers_summary=prev_summary,
            syllabus_dict=syl_dict,
            sections=effective_sections,
            difficulty_distribution=diff_d,
            unit_weightage=unit_w,
            chapter_weightage=chap_w,
            max_marks=effective_max_marks,
        )
    except AIProviderUnavailableError as exc:
        raise HTTPException(
            status_code=getattr(exc, "status_code", status.HTTP_503_SERVICE_UNAVAILABLE),
            detail=str(exc),
        ) from exc

    school_heading = (
        payload.school_name_heading.strip()
        if payload.school_name_heading and payload.school_name_heading.strip()
        else (current_user.school.school_name if current_user.school else "School")
    )
    paper_heading = (
        payload.paper_heading.strip()
        if payload.paper_heading and payload.paper_heading.strip()
        else payload.exam_name.strip()
    )

    now = datetime.now(timezone.utc)
    selected_ids = [p.id for p in prev_papers]
    paper = GeneratedQuestionPaper(
        school_id=current_user.school_id,
        created_by=current_user.id,
        board_name=payload.board_name.strip(),
        class_name=payload.class_name.strip(),
        group_id=resolved_gid,
        group_name=resolved_gname,
        subject_id=resolved_sid,
        medium=payload.medium.strip(),
        subject=resolved_subject,
        exam_name=payload.exam_name.strip(),
        paper_heading=paper_heading,
        school_name_heading=school_heading,
        academic_year=payload.academic_year.strip(),
        exam_date=payload.exam_date.strip() if payload.exam_date else None,
        duration=effective_duration,
        max_marks=effective_max_marks,
        instructions=effective_instructions,
        generation_mode="previous_papers",
        source_previous_paper_ids_json=json.dumps(selected_ids),
        syllabus_id=payload.syllabus_id,
        blueprint_id=payload.blueprint_id,
        paper_status="Draft",
        ai_provider=provider_label,
        created_at=now,
        updated_at=now,
    )
    db.add(paper)
    db.flush()

    ai_by_idx = {
        int(s.get("section_index", i)): s.get("questions", [])
        for i, s in enumerate(generated_sections, start=1)
    }
    seq = 1
    for s_idx, sec_in in enumerate(effective_sections, start=1):
        sec_obj = GeneratedPaperSection(
            generated_paper_id=paper.id,
            section_order=s_idx,
            section_name=sec_in["section_name"].strip(),
            question_type=sec_in["question_type"].strip(),
            num_questions=int(sec_in["num_questions"]),
            marks_per_question=int(sec_in["marks_per_question"]),
            allow_internal_or=bool(sec_in.get("allow_internal_or", False)),
            allow_duplicates=bool(sec_in.get("allow_duplicates", False)),
            section_total_marks=int(sec_in["num_questions"]) * int(sec_in["marks_per_question"]),
        )
        db.add(sec_obj)
        db.flush()

        for q_raw in ai_by_idx.get(s_idx, []):
            q_text = str(q_raw.get("question_text", "")).strip()
            if not q_text:
                continue
            or_txt = q_raw.get("or_alternative_text")
            or_clean = str(or_txt).strip() if (or_txt and sec_in.get("allow_internal_or", False)) else None
            db.add(
                GeneratedCustomQuestion(
                    generated_paper_id=paper.id,
                    section_id=sec_obj.id,
                    sequential_number=seq,
                    question_text=q_text,
                    or_alternative_text=or_clean,
                    options_json=json.dumps(q_raw.get("options") or [], ensure_ascii=False),
                    subquestions_json="[]",
                    marks=int(sec_in["marks_per_question"]),
                    question_type=sec_in["question_type"].strip(),
                    difficulty=str(q_raw.get("difficulty") or "Medium"),
                    unit_name=q_raw.get("unit_name"),
                    chapter_name=q_raw.get("chapter_name"),
                    topic_name=q_raw.get("topic_name"),
                    source_mode="ai",
                )
            )
            seq += 1

    _record_history(
        db,
        paper_id=paper.id,
        school_id=current_user.school_id,
        actor_id=current_user.id,
        mode="previous_papers",
        action="PREV_PAPER_AI_GENERATED",
        details=(
            f"Generated new paper '{paper_heading}' from {len(selected_ids)} previous paper(s) "
            f"{selected_ids}, syllabus #{payload.syllabus_id}, blueprint #{payload.blueprint_id} via {provider_label}."
        ),
    )
    db.commit()
    return _sync_validation_cache(db, paper.id)


@router.get("/{paper_id}")
def get_generated_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated paper not found.")
    ensure_school_access(current_user, paper.school_id)
    return _serialize_detail(paper, db)


@router.put("/{paper_id}")
def update_generated_paper(
    paper_id: int,
    payload: FlexiblePaperUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    paper = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated paper not found.")
    ensure_school_access(current_user, paper.school_id)
    _ensure_paper_editable(paper)

    if payload.exam_name is not None:
        paper.exam_name = payload.exam_name.strip()
    if payload.paper_heading is not None:
        paper.paper_heading = payload.paper_heading.strip()
    if payload.school_name_heading is not None:
        paper.school_name_heading = payload.school_name_heading.strip()
    if payload.exam_date is not None:
        paper.exam_date = payload.exam_date.strip() or None
    if payload.duration is not None:
        paper.duration = payload.duration.strip()
    if payload.max_marks is not None:
        paper.max_marks = payload.max_marks
    if payload.instructions is not None:
        paper.instructions = payload.instructions.strip()
    if payload.syllabus_id is not None:
        _load_syllabus_dict(db, payload.syllabus_id, current_user)
        paper.syllabus_id = payload.syllabus_id
    if payload.blueprint_id is not None:
        paper.blueprint_id = payload.blueprint_id
    paper.updated_at = datetime.now(timezone.utc)

    try:
        if payload.sections is not None:
            _attach_sections(db, paper, payload.sections, current_user, payload.include_shared_bank)
        db.commit()
    except HTTPException:
        db.rollback()
        raise

    return _sync_validation_cache(db, paper_id)


@router.post("/{paper_id}/custom-questions", status_code=status.HTTP_201_CREATED)
def add_custom_question(
    paper_id: int,
    payload: CustomQuestionIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    paper = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    ensure_school_access(current_user, paper.school_id)
    _ensure_paper_editable(paper)
    if paper.generation_mode not in CUSTOM_MODES:
        raise HTTPException(status_code=400, detail="Custom questions apply only to AI, previous-paper, or manual papers.")

    sec = None
    if payload.section_id is not None:
        sec = (
            db.query(GeneratedPaperSection)
            .filter(
                GeneratedPaperSection.id == payload.section_id,
                GeneratedPaperSection.generated_paper_id == paper.id,
            )
            .first()
        )
    if sec is None:
        sec = (
            db.query(GeneratedPaperSection)
            .filter(GeneratedPaperSection.generated_paper_id == paper.id)
            .order_by(GeneratedPaperSection.section_order.asc())
            .first()
        )
    if sec is None:
        raise HTTPException(status_code=400, detail="Paper has no sections.")

    db.add(
        GeneratedCustomQuestion(
            generated_paper_id=paper.id,
            section_id=sec.id,
            sequential_number=9999,
            question_text=payload.question_text.strip(),
            or_alternative_text=(payload.or_alternative_text or "").strip() or None,
            options_json=json.dumps(payload.options or [], ensure_ascii=False),
            subquestions_json=json.dumps(payload.subquestions or [], ensure_ascii=False),
            marks=payload.marks,
            question_type=payload.question_type.strip(),
            difficulty=payload.difficulty.strip(),
            unit_name=(payload.unit_name or "").strip() or None,
            chapter_name=(payload.chapter_name or "").strip() or None,
            topic_name=(payload.topic_name or "").strip() or None,
            source_mode="manual",
        )
    )
    db.flush()
    _resequence_custom_questions(db, paper.id)
    db.commit()
    return _sync_validation_cache(db, paper.id)


@router.put("/{paper_id}/custom-questions/{question_id}")
def update_custom_question(
    paper_id: int,
    question_id: int,
    payload: CustomQuestionUpdateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    paper = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    ensure_school_access(current_user, paper.school_id)
    _ensure_paper_editable(paper)

    cq = (
        db.query(GeneratedCustomQuestion)
        .filter(
            GeneratedCustomQuestion.id == question_id,
            GeneratedCustomQuestion.generated_paper_id == paper.id,
        )
        .first()
    )
    if cq is None:
        raise HTTPException(status_code=404, detail="Question not found.")

    if payload.question_text is not None:
        cq.question_text = payload.question_text.strip()
    if payload.or_alternative_text is not None:
        cq.or_alternative_text = payload.or_alternative_text.strip() or None
    if payload.options is not None:
        cq.options_json = json.dumps(payload.options, ensure_ascii=False)
    if payload.subquestions is not None:
        cq.subquestions_json = json.dumps(payload.subquestions, ensure_ascii=False)
    if payload.marks is not None:
        cq.marks = payload.marks
    if payload.question_type is not None:
        cq.question_type = payload.question_type.strip()
    if payload.difficulty is not None:
        cq.difficulty = payload.difficulty.strip()
    if payload.unit_name is not None:
        cq.unit_name = payload.unit_name.strip() or None
    if payload.chapter_name is not None:
        cq.chapter_name = payload.chapter_name.strip() or None
    if payload.topic_name is not None:
        cq.topic_name = payload.topic_name.strip() or None
    cq.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _sync_validation_cache(db, paper.id)


@router.delete("/{paper_id}/custom-questions/{question_id}")
def delete_custom_question(
    paper_id: int,
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    paper = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    ensure_school_access(current_user, paper.school_id)
    _ensure_paper_editable(paper)

    cq = (
        db.query(GeneratedCustomQuestion)
        .filter(
            GeneratedCustomQuestion.id == question_id,
            GeneratedCustomQuestion.generated_paper_id == paper.id,
        )
        .first()
    )
    if cq is None:
        raise HTTPException(status_code=404, detail="Question not found.")

    db.delete(cq)
    db.flush()
    _resequence_custom_questions(db, paper.id)
    db.commit()
    return _sync_validation_cache(db, paper.id)


@router.post("/{paper_id}/custom-questions/reorder")
def reorder_custom_questions(
    paper_id: int,
    payload: ReorderCustomQuestionsIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    paper = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    ensure_school_access(current_user, paper.school_id)
    _ensure_paper_editable(paper)

    cqs = {
        cq.id: cq
        for cq in db.query(GeneratedCustomQuestion)
        .filter(GeneratedCustomQuestion.generated_paper_id == paper.id)
        .all()
    }
    seq = 1
    for qid in payload.ordered_question_ids:
        if qid in cqs:
            cqs[qid].sequential_number = seq
            seq += 1
    for qid, cq in cqs.items():
        if qid not in payload.ordered_question_ids:
            cq.sequential_number = seq
            seq += 1
    db.commit()
    return _sync_validation_cache(db, paper.id)


@router.post("/{paper_id}/custom-questions/{question_id}/regenerate")
def regenerate_one_custom_question(
    paper_id: int,
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    ensure_school_access(current_user, paper.school_id)
    _ensure_paper_editable(paper)
    if not paper.syllabus_id:
        raise HTTPException(status_code=400, detail="This paper is not linked to an uploaded syllabus.")

    cq = (
        db.query(GeneratedCustomQuestion)
        .filter(
            GeneratedCustomQuestion.id == question_id,
            GeneratedCustomQuestion.generated_paper_id == paper.id,
        )
        .first()
    )
    if cq is None:
        raise HTTPException(status_code=404, detail="Question not found.")

    sec = db.query(GeneratedPaperSection).filter(GeneratedPaperSection.id == cq.section_id).first()
    syl_dict = _load_syllabus_dict(db, paper.syllabus_id, current_user)
    avoid = [q.question_text for q in paper.custom_questions if q.id != cq.id]
    try:
        new_q, provider_label = regenerate_single_question_ai(
            syllabus_dict=syl_dict,
            question_type=cq.question_type,
            marks=cq.marks,
            difficulty=cq.difficulty,
            allow_internal_or=bool(sec.allow_internal_or) if sec else False,
            unit_name=cq.unit_name,
            chapter_name=cq.chapter_name,
            avoid_texts=avoid,
        )
    except AIProviderUnavailableError as exc:
        raise HTTPException(
            status_code=getattr(exc, "status_code", 503),
            detail=str(exc),
        ) from exc

    cq.question_text = str(new_q["question_text"]).strip()
    cq.or_alternative_text = (
        str(new_q.get("or_alternative_text")).strip()
        if (new_q.get("or_alternative_text") and sec and sec.allow_internal_or)
        else None
    )
    cq.options_json = json.dumps(new_q.get("options") or [], ensure_ascii=False)
    cq.unit_name = new_q.get("unit_name") or cq.unit_name
    cq.chapter_name = new_q.get("chapter_name") or cq.chapter_name
    cq.topic_name = new_q.get("topic_name") or cq.topic_name
    cq.source_mode = "ai"
    cq.updated_at = datetime.now(timezone.utc)
    paper.ai_provider = provider_label
    _record_history(
        db,
        paper_id=paper.id,
        school_id=paper.school_id,
        actor_id=current_user.id,
        mode="ai_syllabus",
        action="QUESTION_REGENERATED",
        details=f"Regenerated Q{cq.sequential_number} using {provider_label}.",
    )
    db.commit()
    return _sync_validation_cache(db, paper.id)


@router.post("/{paper_id}/regenerate-all")
def regenerate_entire_ai_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    ensure_school_access(current_user, paper.school_id)
    _ensure_paper_editable(paper)
    if not paper.syllabus_id:
        raise HTTPException(status_code=400, detail="This paper is not linked to an uploaded syllabus.")

    syl_dict = _load_syllabus_dict(db, paper.syllabus_id, current_user)
    sec_specs = [
        {
            "section_name": s.section_name,
            "question_type": s.question_type,
            "num_questions": s.num_questions,
            "marks_per_question": s.marks_per_question,
            "allow_internal_or": bool(s.allow_internal_or),
        }
        for s in paper.sections
    ]
    prev_ids = _safe_json_list(paper.source_previous_paper_ids_json)
    try:
        if paper.generation_mode == "previous_papers" and prev_ids:
            _, prev_summary = _build_previous_papers_summary(
                db=db,
                previous_paper_ids=prev_ids,
                school_id=paper.school_id,
                class_name=paper.class_name,
                subject=paper.subject,
                group_id=paper.group_id,
            )
            gen_sections, provider_label = generate_paper_from_previous_papers_ai(
                previous_papers_summary=prev_summary,
                syllabus_dict=syl_dict,
                sections=sec_specs,
                max_marks=paper.max_marks,
            )
        else:
            gen_sections, provider_label = generate_paper_questions_ai(
                syllabus_dict=syl_dict,
                sections=sec_specs,
            )
    except AIProviderUnavailableError as exc:
        raise HTTPException(
            status_code=getattr(exc, "status_code", 503),
            detail=str(exc),
        ) from exc

    db.query(GeneratedCustomQuestion).filter(
        GeneratedCustomQuestion.generated_paper_id == paper.id
    ).delete(synchronize_session=False)
    db.flush()

    ai_by_idx = {int(s.get("section_index", i)): s.get("questions", []) for i, s in enumerate(gen_sections, start=1)}
    seq = 1
    for s_idx, sec in enumerate(paper.sections, start=1):
        for q_raw in ai_by_idx.get(s_idx, []):
            q_text = str(q_raw.get("question_text", "")).strip()
            if not q_text:
                continue
            or_txt = q_raw.get("or_alternative_text")
            db.add(
                GeneratedCustomQuestion(
                    generated_paper_id=paper.id,
                    section_id=sec.id,
                    sequential_number=seq,
                    question_text=q_text,
                    or_alternative_text=str(or_txt).strip()
                    if (or_txt and sec.allow_internal_or)
                    else None,
                    options_json=json.dumps(q_raw.get("options") or [], ensure_ascii=False),
                    subquestions_json="[]",
                    marks=sec.marks_per_question,
                    question_type=sec.question_type,
                    difficulty=str(q_raw.get("difficulty") or "Medium"),
                    unit_name=q_raw.get("unit_name"),
                    chapter_name=q_raw.get("chapter_name"),
                    topic_name=q_raw.get("topic_name"),
                    source_mode="ai",
                )
            )
            seq += 1
    paper.ai_provider = provider_label
    _record_history(
        db,
        paper_id=paper.id,
        school_id=paper.school_id,
        actor_id=current_user.id,
        mode="ai_syllabus",
        action="PAPER_REGENERATED",
        details=f"Regenerated entire paper using {provider_label}.",
    )
    db.commit()
    return _sync_validation_cache(db, paper.id)


@router.post("/{paper_id}/submit-to-hod")
def submit_paper_to_hod(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    """
    Common Teacher Review -> Submit to HOD for Approval workflow.
    Applies to ALL generation modes (previous_papers, question_bank, ai_syllabus, manual).
    """
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated question paper not found.")
    ensure_school_access(current_user, paper.school_id)
    if (paper.paper_status or "Draft") in LOCKED_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Paper cannot be submitted because its status is already '{paper.paper_status}'.",
        )

    validation = validate_generated_paper(paper)
    if not validation.valid:
        raise HTTPException(
            status_code=400,
            detail="Cannot submit to HOD until blueprint & marks validation passes: "
            + " | ".join(validation.errors),
        )

    now = datetime.now(timezone.utc)
    paper.paper_status = "Pending HOD Approval"
    paper.submitted_by = current_user.id
    paper.submitted_at = now
    paper.marks_valid = True
    paper.calculated_total_marks = validation.selected_total_marks
    paper.updated_at = now

    db.add(
        PaperApprovalHistory(
            generated_paper_id=paper.id,
            school_id=paper.school_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
            decision="Submitted",
            comment=(
                f"Submitted for HOD approval ({paper.generation_mode}, "
                f"{paper.class_name} {paper.subject}, {paper.max_marks} marks)."
            ),
            created_at=now,
        )
    )
    _record_history(
        db,
        paper_id=paper.id,
        school_id=paper.school_id,
        actor_id=current_user.id,
        mode=paper.generation_mode or "question_bank",
        action="SUBMITTED_TO_HOD",
        details=f"Teacher {current_user.name} submitted '{paper.paper_heading}' to HOD for approval.",
    )
    _notify_school_hods(
        db,
        school_id=paper.school_id,
        title="New Question Paper Pending Approval",
        message=(
            f"{current_user.name} submitted '{paper.paper_heading}' "
            f"({paper.class_name}{' - ' + paper.group_name if paper.group_name else ''}, "
            f"{paper.subject}, {paper.max_marks} marks) for HOD approval."
        ),
        reference_id=paper.id,
    )
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="PAPER_SUBMITTED_TO_HOD",
        details=f"Submitted generated paper '{paper.paper_heading}' (#{paper.id}) for HOD approval.",
        school_id=paper.school_id,
    )
    return _serialize_detail(_load_generated_paper(db, paper_id), db)


@router.post("/{paper_id}/hod-decision")
def hod_decide_paper(
    paper_id: int,
    payload: HodPaperDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HOD")),
):
    """
    HOD approval endpoint for submitted question papers.
    Supports: Approved | Rejected | Returned for Correction.
    """
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated question paper not found.")
    ensure_school_access(current_user, paper.school_id)

    decision = payload.decision.strip()
    if decision not in VALID_HOD_DECISIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid decision. Allowed: {', '.join(sorted(VALID_HOD_DECISIONS))}.",
        )
    if (paper.paper_status or "Draft") != "Pending HOD Approval":
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot apply HOD decision while paper status is '{paper.paper_status}'. "
                "Only papers with status 'Pending HOD Approval' can be reviewed."
            ),
        )
    comment = (payload.comment or "").strip()
    if decision in {"Rejected", "Returned for Correction"} and len(comment) < 3:
        raise HTTPException(
            status_code=400,
            detail=f"Please provide a clear reason or feedback comment when marking a paper as '{decision}'.",
        )

    now = datetime.now(timezone.utc)
    paper.paper_status = decision
    paper.hod_decision_by = current_user.id
    paper.hod_decision_at = now
    paper.hod_comment = comment or None
    paper.updated_at = now

    db.add(
        PaperApprovalHistory(
            generated_paper_id=paper.id,
            school_id=paper.school_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
            decision=decision,
            comment=comment or None,
            created_at=now,
        )
    )
    _record_history(
        db,
        paper_id=paper.id,
        school_id=paper.school_id,
        actor_id=current_user.id,
        mode=paper.generation_mode or "question_bank",
        action=f"HOD_{decision.upper().replace(' ', '_')}",
        details=f"HOD {current_user.name} marked '{paper.paper_heading}' as {decision}. {comment}",
    )
    notify_target = paper.submitted_by or paper.created_by
    if notify_target:
        _notify_user(
            db,
            recipient_id=notify_target,
            title=f"Question Paper {decision}",
            message=(
                f"HOD {current_user.name} marked '{paper.paper_heading}' as '{decision}'."
                + (f" Feedback: {comment}" if comment else "")
            ),
            reference_id=paper.id,
        )
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="PAPER_HOD_DECISION",
        details=f"HOD marked generated paper '{paper.paper_heading}' (#{paper.id}) as '{decision}'.",
        school_id=paper.school_id,
    )
    return _serialize_detail(_load_generated_paper(db, paper_id), db)


@router.get("/{paper_id}/approval-history")
def get_paper_approval_history(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    paper = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated question paper not found.")
    ensure_school_access(current_user, paper.school_id)
    return _serialize_approval_history(db, paper_id)


@router.post("/{paper_id}/finalize")
def finalize_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    """Kept for backwards compatibility; does NOT grant HOD Approved status."""
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    ensure_school_access(current_user, paper.school_id)
    _ensure_paper_editable(paper)

    validation = validate_generated_paper(paper)
    if not validation.valid:
        raise HTTPException(
            status_code=400,
            detail="Cannot finalize paper until blueprint validation passes: "
            + " | ".join(validation.errors),
        )
    paper.paper_status = "Draft"
    paper.marks_valid = True
    paper.calculated_total_marks = validation.selected_total_marks
    paper.updated_at = datetime.now(timezone.utc)
    _record_history(
        db,
        paper_id=paper.id,
        school_id=paper.school_id,
        actor_id=current_user.id,
        mode=paper.generation_mode or "question_bank",
        action="PAPER_SAVED_DRAFT",
        details=f"Saved validated draft '{paper.paper_heading}' ({paper.max_marks} marks). Ready for HOD submission.",
    )
    db.commit()
    return _serialize_detail(_load_generated_paper(db, paper_id), db)


@router.get("/{paper_id}/history")
def get_paper_history(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    paper = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    ensure_school_access(current_user, paper.school_id)
    rows = (
        db.query(PaperGenerationHistory)
        .filter(PaperGenerationHistory.generated_paper_id == paper_id)
        .order_by(PaperGenerationHistory.created_at.desc(), PaperGenerationHistory.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "mode": r.mode,
            "action": r.action,
            "details": r.details,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.delete("/{paper_id}")
def delete_generated_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "Platform Admin")),
):
    paper = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated paper not found.")

    ensure_school_access(current_user, paper.school_id)
    if current_user.role == "Teacher" and paper.created_by != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete generated papers that you created.",
        )
    if current_user.role == "Teacher" and (paper.paper_status or "Draft") in LOCKED_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete a question paper with status '{paper.paper_status}'.",
        )

    heading = paper.paper_heading
    school_id = paper.school_id
    db.delete(paper)
    db.commit()

    record_activity(
        db,
        actor=current_user,
        action="GENERATED_PAPER_DELETED",
        details=f"Deleted generated question paper '{heading}' (#{paper_id}).",
        school_id=school_id,
    )
    return {"message": f"Generated question paper '{heading}' deleted successfully."}


@router.get("/{paper_id}/export/pdf")
def export_generated_paper_pdf(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated paper not found.")

    ensure_school_access(current_user, paper.school_id)

    validation = validate_generated_paper(paper)
    if not validation.valid:
        raise HTTPException(
            status_code=400,
            detail="Cannot export PDF until marks validation passes: " + " | ".join(validation.errors),
        )

    pdf_bytes = export_paper_to_pdf(paper)
    filename = _safe_export_filename(paper, "pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{paper_id}/export/docx")
def export_generated_paper_docx(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated paper not found.")

    ensure_school_access(current_user, paper.school_id)

    validation = validate_generated_paper(paper)
    if not validation.valid:
        raise HTTPException(
            status_code=400,
            detail="Cannot export DOCX until marks validation passes: " + " | ".join(validation.errors),
        )

    docx_bytes = export_paper_to_docx(paper)
    filename = _safe_export_filename(paper, "docx")
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{paper_id}/export/images")
def export_generated_paper_images(
    paper_id: int,
    format: str = "png",
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    paper = _load_generated_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Generated paper not found.")

    ensure_school_access(current_user, paper.school_id)

    validation = validate_generated_paper(paper)
    if not validation.valid:
        raise HTTPException(
            status_code=400,
            detail="Cannot export images until marks validation passes: " + " | ".join(validation.errors),
        )

    img_bytes, media_type, ext = export_paper_to_images(paper, image_format=format)
    filename = _safe_export_filename(paper, ext)
    return Response(
        content=img_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
