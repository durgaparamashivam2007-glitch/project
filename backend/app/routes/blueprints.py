import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.config import BOARD_NAME
from app.database import get_db
from app.models import Blueprint, BlueprintSection, Syllabus, User
from app.services.activity_service import record_activity
from app.services.auth_service import ensure_school_access, require_roles
from app.services.group_validation import resolve_and_validate_class_group_subject

router = APIRouter(prefix="/api/blueprints", tags=["Blueprints"])

VALID_QUESTION_TYPES = {"MCQ", "Very Short Answer", "Short Answer", "Long Answer"}


class BlueprintSectionIn(BaseModel):
    section_name: str = Field(..., min_length=1, max_length=120)
    question_type: str = Field(..., min_length=2, max_length=60)
    num_questions: int = Field(..., ge=1, le=100)
    marks_per_question: int = Field(..., ge=1, le=50)
    allow_internal_or: bool = False
    allow_duplicates: bool = False


class UnitWeightageIn(BaseModel):
    unit_number: str = Field(..., min_length=1, max_length=30)
    unit_name: str = Field(..., min_length=1, max_length=200)
    marks: int = Field(..., ge=0)


class ChapterWeightageIn(BaseModel):
    chapter_name: str = Field(..., min_length=1, max_length=200)
    unit_name: str = Field(default="", max_length=200)
    marks: int = Field(..., ge=0)
    num_questions: int = Field(default=1, ge=0, le=500)


class DifficultyDistIn(BaseModel):
    Easy: int = Field(default=30, ge=0, le=100)
    Medium: int = Field(default=50, ge=0, le=100)
    Difficult: int = Field(default=20, ge=0, le=100)


class BlueprintPayload(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    board_name: str = Field(default=BOARD_NAME, min_length=2, max_length=150)
    class_name: str = Field(..., min_length=2, max_length=50)
    group_id: Optional[int] = None
    subject_id: Optional[int] = None
    medium: str = Field(default="English", min_length=2, max_length=50)
    subject: str = Field(..., min_length=2, max_length=100)
    academic_year: str = Field(..., min_length=4, max_length=20)
    exam_name: str = Field(..., min_length=2, max_length=200)
    max_marks: int = Field(..., ge=1)
    duration: str = Field(default="3 Hours", min_length=1, max_length=60)
    instructions: Optional[str] = None
    syllabus_id: Optional[int] = None
    sections: list[BlueprintSectionIn] = Field(..., min_length=1)
    unit_weightage: list[UnitWeightageIn] = []
    chapter_weightage: list[ChapterWeightageIn] = []
    difficulty_distribution: DifficultyDistIn = Field(default_factory=DifficultyDistIn)


def _safe_json(raw: Optional[str], fallback):
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


def compute_blueprint_validation(payload_like: dict) -> dict:
    """
    Validate section marks (OR counted ONCE), flexible teacher-configured max_marks,
    unit/chapter weightage, difficulty distribution (%), and question type distribution.
    """
    errors: list[str] = []
    max_marks = int(payload_like.get("max_marks") or 0)
    if max_marks <= 0:
        errors.append("Maximum marks must be greater than 0.")

    sections = payload_like.get("sections", [])
    if not sections:
        errors.append("At least one blueprint section is required.")

    sections_total = 0
    type_dist: dict[str, int] = {}
    for sec in sections:
        nq = int(sec["num_questions"])
        mpq = int(sec["marks_per_question"])
        st = nq * mpq  # Internal OR alternatives do NOT increase section total marks
        sections_total += st
        qtype = str(sec["question_type"]).strip()
        type_dist[qtype] = type_dist.get(qtype, 0) + st

    if sections_total != max_marks:
        errors.append(
            f"Total section marks ({sections_total}) must equal Maximum Marks ({max_marks})."
        )

    unit_weightage = payload_like.get("unit_weightage", [])
    unit_total = sum(int(u.get("marks", 0)) for u in unit_weightage)
    units_out = []
    for u in unit_weightage:
        m = int(u.get("marks", 0))
        pct = round((m / max_marks) * 100, 1) if max_marks > 0 else 0.0
        units_out.append({**u, "percentage": pct})

    if unit_weightage and unit_total != max_marks:
        errors.append(
            f"Unit-wise weightage total ({unit_total} marks) must equal Maximum Marks ({max_marks})."
        )

    chapter_weightage = payload_like.get("chapter_weightage", [])
    chapter_total = sum(int(c.get("marks", 0)) for c in chapter_weightage)
    if chapter_weightage and chapter_total != max_marks:
        errors.append(
            f"Chapter-wise weightage total ({chapter_total} marks) must equal Maximum Marks ({max_marks})."
        )

    diff = payload_like.get("difficulty_distribution", {"Easy": 30, "Medium": 50, "Difficult": 20})
    diff_total = int(diff.get("Easy", 0)) + int(diff.get("Medium", 0)) + int(diff.get("Difficult", 0))
    if diff_total != 100:
        errors.append(
            f"Difficulty distribution percentages must sum to 100% (currently {diff_total}%)."
        )

    return {
        "valid": len(errors) == 0,
        "max_marks": max_marks,
        "sections_total_marks": sections_total,
        "unit_total_marks": unit_total,
        "chapter_total_marks": chapter_total,
        "difficulty_total_percent": diff_total,
        "unit_weightage_with_pct": units_out,
        "question_type_distribution": type_dist,
        "errors": errors,
    }


def _serialize_blueprint(bp: Blueprint) -> dict:
    sections_list = [
        {
            "id": s.id,
            "section_order": s.section_order,
            "section_name": s.section_name,
            "question_type": s.question_type,
            "num_questions": s.num_questions,
            "marks_per_question": s.marks_per_question,
            "allow_internal_or": bool(s.allow_internal_or),
            "allow_duplicates": bool(s.allow_duplicates),
            "section_total_marks": s.section_total_marks,
        }
        for s in bp.sections
    ]
    unit_w = _safe_json(bp.unit_weightage_json, [])
    chap_w = _safe_json(bp.chapter_weightage_json, [])
    diff_d = _safe_json(bp.difficulty_distribution_json, {"Easy": 30, "Medium": 50, "Difficult": 20})
    validation = compute_blueprint_validation(
        {
            "max_marks": bp.max_marks,
            "sections": sections_list,
            "unit_weightage": unit_w,
            "chapter_weightage": chap_w,
            "difficulty_distribution": diff_d,
        }
    )
    return {
        "id": bp.id,
        "school_id": bp.school_id,
        "school_name": bp.school.school_name if bp.school else "Unknown School",
        "created_by": bp.created_by,
        "created_by_name": bp.creator.name if bp.creator else "Unknown User",
        "name": bp.name,
        "board_name": bp.board_name,
        "class_name": bp.class_name,
        "group_id": bp.group_id,
        "group_name": bp.group_name,
        "subject_id": bp.subject_id,
        "medium": bp.medium,
        "subject": bp.subject,
        "academic_year": bp.academic_year,
        "exam_name": bp.exam_name,
        "max_marks": bp.max_marks,
        "duration": bp.duration,
        "instructions": bp.instructions or "",
        "syllabus_id": bp.syllabus_id,
        "syllabus_title": bp.syllabus.title if bp.syllabus else None,
        "sections": sections_list,
        "unit_weightage": validation["unit_weightage_with_pct"],
        "chapter_weightage": chap_w,
        "difficulty_distribution": diff_d,
        "type_distribution": validation["question_type_distribution"],
        "validation": validation,
        "created_at": bp.created_at,
        "updated_at": bp.updated_at,
    }


def _load_blueprint(db: Session, bp_id: int) -> Blueprint | None:
    return (
        db.query(Blueprint)
        .options(
            joinedload(Blueprint.school),
            joinedload(Blueprint.creator),
            joinedload(Blueprint.syllabus),
            joinedload(Blueprint.sections),
        )
        .filter(Blueprint.id == bp_id)
        .first()
    )


def _validate_syllabus_ref(db: Session, syllabus_id: Optional[int], user: User) -> None:
    if syllabus_id is None:
        return
    syl = db.query(Syllabus).filter(Syllabus.id == syllabus_id).first()
    if syl is None:
        raise HTTPException(status_code=404, detail="Referenced syllabus not found.")
    ensure_school_access(user, syl.school_id)


@router.post("/validate")
def validate_blueprint_endpoint(
    payload: BlueprintPayload,
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    return compute_blueprint_validation(payload.model_dump())


@router.get("")
def list_blueprints(
    class_name: Optional[str] = None,
    subject: Optional[str] = None,
    group_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    query = db.query(Blueprint).options(
        joinedload(Blueprint.school),
        joinedload(Blueprint.creator),
        joinedload(Blueprint.syllabus),
        joinedload(Blueprint.sections),
    )
    if current_user.role != "Platform Admin":
        if current_user.school_id is None:
            return []
        query = query.filter(Blueprint.school_id == current_user.school_id)
    if class_name:
        query = query.filter(Blueprint.class_name == class_name.strip())
    if group_id is not None:
        query = query.filter(Blueprint.group_id == group_id)
    if subject_id is not None:
        query = query.filter(Blueprint.subject_id == subject_id)
    if subject:
        query = query.filter(Blueprint.subject.ilike(subject.strip()))

    rows = query.order_by(Blueprint.updated_at.desc(), Blueprint.id.desc()).all()
    return [_serialize_blueprint(bp) for bp in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_blueprint(
    payload: BlueprintPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    if current_user.school_id is None:
        raise HTTPException(status_code=400, detail="Teacher must belong to a school.")
    _validate_syllabus_ref(db, payload.syllabus_id, current_user)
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

    validation = compute_blueprint_validation(payload.model_dump())
    now = datetime.now(timezone.utc)
    bp = Blueprint(
        school_id=current_user.school_id,
        created_by=current_user.id,
        name=payload.name.strip(),
        board_name=payload.board_name.strip(),
        class_name=payload.class_name.strip(),
        group_id=resolved_gid,
        group_name=resolved_gname,
        subject_id=resolved_sid,
        medium=payload.medium.strip(),
        subject=resolved_subject,
        academic_year=payload.academic_year.strip(),
        exam_name=payload.exam_name.strip(),
        max_marks=payload.max_marks,
        duration=payload.duration.strip(),
        instructions=(payload.instructions or "").strip() or None,
        syllabus_id=payload.syllabus_id,
        unit_weightage_json=json.dumps([u.model_dump() for u in payload.unit_weightage]),
        chapter_weightage_json=json.dumps([c.model_dump() for c in payload.chapter_weightage]),
        difficulty_distribution_json=json.dumps(payload.difficulty_distribution.model_dump()),
        type_distribution_json=json.dumps(validation["question_type_distribution"]),
        created_at=now,
        updated_at=now,
    )
    db.add(bp)
    db.flush()

    for idx, sec in enumerate(payload.sections, start=1):
        db.add(
            BlueprintSection(
                blueprint_id=bp.id,
                section_order=idx,
                section_name=sec.section_name.strip(),
                question_type=sec.question_type.strip(),
                num_questions=sec.num_questions,
                marks_per_question=sec.marks_per_question,
                allow_internal_or=sec.allow_internal_or,
                allow_duplicates=sec.allow_duplicates,
                section_total_marks=sec.num_questions * sec.marks_per_question,
            )
        )

    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="BLUEPRINT_CREATED",
        details=f"Created blueprint '{bp.name}' ({bp.class_name} {bp.subject}, {bp.max_marks} marks).",
        school_id=bp.school_id,
    )
    loaded = _load_blueprint(db, bp.id)
    return _serialize_blueprint(loaded)


@router.get("/{blueprint_id}")
def get_blueprint(
    blueprint_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    bp = _load_blueprint(db, blueprint_id)
    if bp is None:
        raise HTTPException(status_code=404, detail="Blueprint not found.")
    ensure_school_access(current_user, bp.school_id)
    return _serialize_blueprint(bp)


@router.put("/{blueprint_id}")
def update_blueprint(
    blueprint_id: int,
    payload: BlueprintPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    bp = db.query(Blueprint).filter(Blueprint.id == blueprint_id).first()
    if bp is None:
        raise HTTPException(status_code=404, detail="Blueprint not found.")
    ensure_school_access(current_user, bp.school_id)
    if bp.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="You can only edit blueprints you created.")
    _validate_syllabus_ref(db, payload.syllabus_id, current_user)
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

    validation = compute_blueprint_validation(payload.model_dump())
    bp.name = payload.name.strip()
    bp.board_name = payload.board_name.strip()
    bp.class_name = payload.class_name.strip()
    bp.group_id = resolved_gid
    bp.group_name = resolved_gname
    bp.subject_id = resolved_sid
    bp.medium = payload.medium.strip()
    bp.subject = resolved_subject
    bp.academic_year = payload.academic_year.strip()
    bp.exam_name = payload.exam_name.strip()
    bp.max_marks = payload.max_marks
    bp.duration = payload.duration.strip()
    bp.instructions = (payload.instructions or "").strip() or None
    bp.syllabus_id = payload.syllabus_id
    bp.unit_weightage_json = json.dumps([u.model_dump() for u in payload.unit_weightage])
    bp.chapter_weightage_json = json.dumps([c.model_dump() for c in payload.chapter_weightage])
    bp.difficulty_distribution_json = json.dumps(payload.difficulty_distribution.model_dump())
    bp.type_distribution_json = json.dumps(validation["question_type_distribution"])
    bp.updated_at = datetime.now(timezone.utc)

    db.query(BlueprintSection).filter(BlueprintSection.blueprint_id == bp.id).delete(
        synchronize_session=False
    )
    db.flush()
    for idx, sec in enumerate(payload.sections, start=1):
        db.add(
            BlueprintSection(
                blueprint_id=bp.id,
                section_order=idx,
                section_name=sec.section_name.strip(),
                question_type=sec.question_type.strip(),
                num_questions=sec.num_questions,
                marks_per_question=sec.marks_per_question,
                allow_internal_or=sec.allow_internal_or,
                allow_duplicates=sec.allow_duplicates,
                section_total_marks=sec.num_questions * sec.marks_per_question,
            )
        )

    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="BLUEPRINT_UPDATED",
        details=f"Updated blueprint '{bp.name}' ({bp.max_marks} marks).",
        school_id=bp.school_id,
    )
    loaded = _load_blueprint(db, bp.id)
    return _serialize_blueprint(loaded)


@router.delete("/{blueprint_id}")
def delete_blueprint(
    blueprint_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "Platform Admin")),
):
    bp = db.query(Blueprint).filter(Blueprint.id == blueprint_id).first()
    if bp is None:
        raise HTTPException(status_code=404, detail="Blueprint not found.")
    ensure_school_access(current_user, bp.school_id)
    if current_user.role == "Teacher" and bp.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="You can only delete blueprints you created.")

    name = bp.name
    school_id = bp.school_id
    db.delete(bp)
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="BLUEPRINT_DELETED",
        details=f"Deleted blueprint '{name}' (#{blueprint_id}).",
        school_id=school_id,
    )
    return {"message": f"Blueprint '{name}' deleted successfully."}
