from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.config import CLASS_10_SUBJECTS
from app.database import get_db
from app.models import (
    Blueprint,
    GeneratedQuestionPaper,
    GroupSubject,
    SchoolGroup,
    Syllabus,
    User,
)
from app.services.activity_service import record_activity
from app.services.auth_service import ensure_school_access, require_roles

router = APIRouter(prefix="/api/school-groups", tags=["School Groups & Subjects"])


class SubjectIn(BaseModel):
    subject_name: str = Field(..., min_length=2, max_length=120)
    subject_code: Optional[str] = Field(default=None, max_length=40)
    is_active: bool = True


class SubjectUpdateIn(BaseModel):
    subject_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    subject_code: Optional[str] = Field(default=None, max_length=40)
    is_active: Optional[bool] = None


class GroupCreateIn(BaseModel):
    class_name: str = Field(default="Class 12", max_length=50)
    group_name: str = Field(..., min_length=2, max_length=150)
    group_code: str = Field(..., min_length=1, max_length=40)
    description: Optional[str] = Field(default=None, max_length=300)
    is_active: bool = True
    subjects: list[SubjectIn] = []


class GroupUpdateIn(BaseModel):
    group_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    group_code: Optional[str] = Field(default=None, min_length=1, max_length=40)
    description: Optional[str] = Field(default=None, max_length=300)
    is_active: Optional[bool] = None


def _validate_single_subject_name(raw_name: str) -> str:
    """Ensure every group subject record holds ONE individual subject name."""
    cleaned = (raw_name or "").strip()
    if len(cleaned) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Subject name must be at least 2 characters.",
        )
    if "," in cleaned or "\n" in cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Please enter only ONE subject per entry (do not combine multiple subjects "
                "with commas). Use '+ Add Another Subject' or click 'Add Subject' separately for each subject."
            ),
        )
    return cleaned


def _count_group_usage(db: Session, group_id: int) -> dict:
    syl_cnt = db.query(Syllabus).filter(Syllabus.group_id == group_id).count()
    bp_cnt = db.query(Blueprint).filter(Blueprint.group_id == group_id).count()
    gp_cnt = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.group_id == group_id).count()
    return {
        "syllabuses": syl_cnt,
        "blueprints": bp_cnt,
        "generated_papers": gp_cnt,
        "total": syl_cnt + bp_cnt + gp_cnt,
    }


def _count_subject_usage(db: Session, subject_id: int) -> dict:
    syl_cnt = db.query(Syllabus).filter(Syllabus.subject_id == subject_id).count()
    bp_cnt = db.query(Blueprint).filter(Blueprint.subject_id == subject_id).count()
    gp_cnt = db.query(GeneratedQuestionPaper).filter(GeneratedQuestionPaper.subject_id == subject_id).count()
    return {
        "syllabuses": syl_cnt,
        "blueprints": bp_cnt,
        "generated_papers": gp_cnt,
        "total": syl_cnt + bp_cnt + gp_cnt,
    }


def _serialize_group(
    group: SchoolGroup,
    db: Session,
    active_subjects_only: bool = False,
) -> dict:
    subjects = [
        s for s in group.subjects if (not active_subjects_only or s.is_active)
    ]
    usage = _count_group_usage(db, group.id)
    return {
        "id": group.id,
        "school_id": group.school_id,
        "school_name": group.school.school_name if group.school else "Unknown School",
        "class_name": group.class_name,
        "group_name": group.group_name,
        "group_code": group.group_code,
        "description": group.description or "",
        "is_active": bool(group.is_active),
        "subject_count": len(subjects),
        "active_subject_count": sum(1 for s in group.subjects if s.is_active),
        "usage": usage,
        "subjects": [
            {
                "id": s.id,
                "group_id": s.group_id,
                "school_id": s.school_id,
                "subject_name": s.subject_name,
                "subject_code": s.subject_code or "",
                "is_active": bool(s.is_active),
                "usage": _count_subject_usage(db, s.id),
                "created_at": s.created_at,
                "updated_at": s.updated_at,
            }
            for s in subjects
        ],
        "created_at": group.created_at,
        "updated_at": group.updated_at,
    }


def _load_group(db: Session, group_id: int) -> SchoolGroup | None:
    return (
        db.query(SchoolGroup)
        .options(selectinload(SchoolGroup.subjects), selectinload(SchoolGroup.school))
        .filter(SchoolGroup.id == group_id)
        .first()
    )


@router.get("/class-10-subjects")
def get_class_10_common_subjects(
    current_user: User = Depends(require_roles("School Admin", "Teacher", "HOD", "Platform Admin")),
):
    return {"class_name": "Class 10", "subjects": CLASS_10_SUBJECTS}


@router.get("")
def list_school_groups(
    class_name: str = "Class 12",
    active_only: bool = False,
    school_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin", "Teacher", "HOD", "Platform Admin")),
):
    query = db.query(SchoolGroup).options(
        selectinload(SchoolGroup.subjects),
        selectinload(SchoolGroup.school),
    )

    if current_user.role == "Platform Admin":
        if school_id is not None:
            query = query.filter(SchoolGroup.school_id == school_id)
    else:
        if current_user.school_id is None:
            return []
        query = query.filter(SchoolGroup.school_id == current_user.school_id)

    if class_name:
        query = query.filter(SchoolGroup.class_name == class_name.strip())

    # Teachers and HODs MUST see only active groups & active subjects
    enforce_active = active_only or current_user.role in {"Teacher", "HOD"}
    if enforce_active:
        query = query.filter(SchoolGroup.is_active.is_(True))

    rows = query.order_by(SchoolGroup.group_name.asc(), SchoolGroup.id.asc()).all()
    return [
        _serialize_group(g, db, active_subjects_only=enforce_active)
        for g in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_school_group(
    payload: GroupCreateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin")),
):
    if current_user.school_id is None:
        raise HTTPException(status_code=400, detail="School Admin account must be assigned to a school.")

    c_norm = (payload.class_name or "Class 12").strip()
    if c_norm != "Class 12":
        raise HTTPException(status_code=400, detail="Academic groups apply to Class 12 only.")

    g_name = payload.group_name.strip()
    g_code = payload.group_code.strip().upper()

    dup_code = (
        db.query(SchoolGroup)
        .filter(
            SchoolGroup.school_id == current_user.school_id,
            SchoolGroup.class_name == c_norm,
            func.lower(SchoolGroup.group_code) == g_code.lower(),
        )
        .first()
    )
    if dup_code is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Group code '{g_code}' already exists in your school.",
        )

    dup_name = (
        db.query(SchoolGroup)
        .filter(
            SchoolGroup.school_id == current_user.school_id,
            SchoolGroup.class_name == c_norm,
            func.lower(SchoolGroup.group_name) == g_name.lower(),
        )
        .first()
    )
    if dup_name is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Group name '{g_name}' already exists in your school.",
        )

    now = datetime.now(timezone.utc)
    group = SchoolGroup(
        school_id=current_user.school_id,
        class_name=c_norm,
        group_name=g_name,
        group_code=g_code,
        description=(payload.description or "").strip() or None,
        is_active=payload.is_active,
        created_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(group)
    db.flush()

    seen_subj: set[str] = set()
    for s_in in payload.subjects:
        raw_s = s_in.subject_name.strip()
        if not raw_s:
            continue
        s_name = _validate_single_subject_name(raw_s)
        if s_name.lower() in seen_subj:
            continue
        seen_subj.add(s_name.lower())
        db.add(
            GroupSubject(
                school_id=current_user.school_id,
                group_id=group.id,
                subject_name=s_name,
                subject_code=(s_in.subject_code or "").strip().upper() or None,
                is_active=s_in.is_active,
                created_at=now,
                updated_at=now,
            )
        )

    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="SCHOOL_GROUP_CREATED",
        details=f"Created Class 12 group '{g_name}' ({g_code}) with {len(seen_subj)} subject(s).",
        school_id=current_user.school_id,
    )
    return _serialize_group(_load_group(db, group.id), db)


@router.get("/{group_id}")
def get_school_group(
    group_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin", "Teacher", "HOD", "Platform Admin")),
):
    group = _load_group(db, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="School group not found.")
    ensure_school_access(current_user, group.school_id)
    if current_user.role in {"Teacher", "HOD"} and not group.is_active:
        raise HTTPException(status_code=404, detail="School group is inactive.")
    return _serialize_group(
        group, db, active_subjects_only=current_user.role in {"Teacher", "HOD"}
    )


@router.put("/{group_id}")
def update_school_group(
    group_id: int,
    payload: GroupUpdateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin")),
):
    group = db.query(SchoolGroup).filter(SchoolGroup.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="School group not found.")
    ensure_school_access(current_user, group.school_id)

    if payload.group_name is not None:
        new_name = payload.group_name.strip()
        dup = (
            db.query(SchoolGroup)
            .filter(
                SchoolGroup.school_id == group.school_id,
                SchoolGroup.class_name == group.class_name,
                func.lower(SchoolGroup.group_name) == new_name.lower(),
                SchoolGroup.id != group.id,
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"Group name '{new_name}' already exists.")
        group.group_name = new_name

    if payload.group_code is not None:
        new_code = payload.group_code.strip().upper()
        dup = (
            db.query(SchoolGroup)
            .filter(
                SchoolGroup.school_id == group.school_id,
                SchoolGroup.class_name == group.class_name,
                func.lower(SchoolGroup.group_code) == new_code.lower(),
                SchoolGroup.id != group.id,
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"Group code '{new_code}' already exists.")
        group.group_code = new_code

    if payload.description is not None:
        group.description = payload.description.strip() or None
    if payload.is_active is not None:
        group.is_active = payload.is_active

    group.updated_at = datetime.now(timezone.utc)
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="SCHOOL_GROUP_UPDATED",
        details=f"Updated Class 12 group '{group.group_name}' (active={group.is_active}).",
        school_id=group.school_id,
    )
    return _serialize_group(_load_group(db, group.id), db)


@router.delete("/{group_id}")
def delete_school_group(
    group_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin")),
):
    group = db.query(SchoolGroup).filter(SchoolGroup.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="School group not found.")
    ensure_school_access(current_user, group.school_id)

    usage = _count_group_usage(db, group.id)
    if usage["total"] > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete group '{group.group_name}' because it is linked to "
                f"{usage['syllabuses']} syllabus(es), {usage['blueprints']} blueprint(s), "
                f"and {usage['generated_papers']} generated paper(s). "
                "Please deactivate the group instead to preserve historical academic records."
            ),
        )

    name = group.group_name
    school_id = group.school_id
    db.delete(group)
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="SCHOOL_GROUP_DELETED",
        details=f"Deleted unused Class 12 group '{name}'.",
        school_id=school_id,
    )
    return {"message": f"Group '{name}' deleted successfully."}


@router.post("/{group_id}/subjects", status_code=status.HTTP_201_CREATED)
def add_subject_to_group(
    group_id: int,
    payload: SubjectIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin")),
):
    group = db.query(SchoolGroup).filter(SchoolGroup.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="School group not found.")
    ensure_school_access(current_user, group.school_id)

    s_name = _validate_single_subject_name(payload.subject_name)
    dup = (
        db.query(GroupSubject)
        .filter(
            GroupSubject.group_id == group.id,
            func.lower(GroupSubject.subject_name) == s_name.lower(),
        )
        .first()
    )
    if dup is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Subject '{s_name}' is already assigned to group '{group.group_name}'.",
        )

    now = datetime.now(timezone.utc)
    subj = GroupSubject(
        school_id=group.school_id,
        group_id=group.id,
        subject_name=s_name,
        subject_code=(payload.subject_code or "").strip().upper() or None,
        is_active=payload.is_active,
        created_at=now,
        updated_at=now,
    )
    db.add(subj)
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="GROUP_SUBJECT_ADDED",
        details=f"Added subject '{s_name}' to group '{group.group_name}'.",
        school_id=group.school_id,
    )
    return _serialize_group(_load_group(db, group.id), db)


@router.put("/{group_id}/subjects/{subject_id}")
def update_group_subject(
    group_id: int,
    subject_id: int,
    payload: SubjectUpdateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin")),
):
    group = db.query(SchoolGroup).filter(SchoolGroup.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="School group not found.")
    ensure_school_access(current_user, group.school_id)

    subj = (
        db.query(GroupSubject)
        .filter(GroupSubject.id == subject_id, GroupSubject.group_id == group.id)
        .first()
    )
    if subj is None:
        raise HTTPException(status_code=404, detail="Subject not found in this group.")

    if payload.subject_name is not None:
        new_name = _validate_single_subject_name(payload.subject_name)
        dup = (
            db.query(GroupSubject)
            .filter(
                GroupSubject.group_id == group.id,
                func.lower(GroupSubject.subject_name) == new_name.lower(),
                GroupSubject.id != subj.id,
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"Subject '{new_name}' already exists in this group.")
        subj.subject_name = new_name

    if payload.subject_code is not None:
        subj.subject_code = payload.subject_code.strip().upper() or None
    if payload.is_active is not None:
        subj.is_active = payload.is_active

    subj.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _serialize_group(_load_group(db, group.id), db)


@router.delete("/{group_id}/subjects/{subject_id}")
def delete_group_subject(
    group_id: int,
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin")),
):
    group = db.query(SchoolGroup).filter(SchoolGroup.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="School group not found.")
    ensure_school_access(current_user, group.school_id)

    subj = (
        db.query(GroupSubject)
        .filter(GroupSubject.id == subject_id, GroupSubject.group_id == group.id)
        .first()
    )
    if subj is None:
        raise HTTPException(status_code=404, detail="Subject not found in this group.")

    usage = _count_subject_usage(db, subj.id)
    if usage["total"] > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot remove subject '{subj.subject_name}' because it is linked to "
                f"{usage['syllabuses']} syllabus(es), {usage['blueprints']} blueprint(s), "
                f"and {usage['generated_papers']} generated paper(s). "
                "Please deactivate it instead to preserve historical records."
            ),
        )

    name = subj.subject_name
    db.delete(subj)
    db.commit()
    record_activity(
        db,
        actor=current_user,
        action="GROUP_SUBJECT_REMOVED",
        details=f"Removed unused subject '{name}' from group '{group.group_name}'.",
        school_id=group.school_id,
    )
    return _serialize_group(_load_group(db, group.id), db)
