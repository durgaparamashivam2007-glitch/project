from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import CLASS_10_SUBJECTS
from app.models import GroupSubject, SchoolGroup


def resolve_and_validate_class_group_subject(
    db: Session,
    school_id: int,
    class_name: str,
    subject_name: str,
    group_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    require_group_for_class_12: bool = True,
) -> tuple[Optional[int], Optional[str], Optional[int], str]:
    """
    Validate class/group/subject combinations strictly per school.
    Returns (group_id, group_name_snapshot, subject_id, canonical_subject_name).

    - Class 10: No group required; subject must be in CLASS_10_SUBJECTS.
    - Class 12: Must belong to an ACTIVE SchoolGroup + ACTIVE GroupSubject in this school.
    """
    c_norm = (class_name or "").strip()
    s_norm = (subject_name or "").strip()

    if c_norm == "Class 10":
        allowed_lower = {x.lower(): x for x in CLASS_10_SUBJECTS}
        if s_norm.lower() not in allowed_lower:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Invalid Class 10 subject '{s_norm}'. "
                    f"Allowed common subjects: {', '.join(CLASS_10_SUBJECTS)}."
                ),
            )
        return None, None, None, allowed_lower[s_norm.lower()]

    if c_norm == "Class 12":
        if group_id is None:
            if require_group_for_class_12:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Academic group selection is required for Class 12.",
                )
            return None, None, None, s_norm

        group = (
            db.query(SchoolGroup)
            .filter(SchoolGroup.id == group_id)
            .first()
        )
        if group is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected Class 12 academic group was not found.",
            )
        if group.school_id != school_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: selected academic group belongs to another school.",
            )
        if not group.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Academic group '{group.group_name}' is currently inactive.",
            )

        subj = None
        if subject_id is not None:
            subj = (
                db.query(GroupSubject)
                .filter(
                    GroupSubject.id == subject_id,
                    GroupSubject.group_id == group.id,
                    GroupSubject.school_id == school_id,
                )
                .first()
            )
        elif s_norm:
            subj = (
                db.query(GroupSubject)
                .filter(
                    GroupSubject.group_id == group.id,
                    GroupSubject.school_id == school_id,
                    func.lower(GroupSubject.subject_name) == s_norm.lower(),
                )
                .first()
            )

        if subj is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Subject '{s_norm}' is not assigned to Class 12 group "
                    f"'{group.group_name}' in your school."
                ),
            )
        if not subj.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Subject '{subj.subject_name}' in group '{group.group_name}' is inactive."
                ),
            )

        return group.id, group.group_name, subj.id, subj.subject_name

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported class '{c_norm}'. Allowed: Class 10, Class 12.",
    )
