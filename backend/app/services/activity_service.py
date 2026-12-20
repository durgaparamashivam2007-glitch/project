from typing import Optional
from sqlalchemy.orm import Session

from app.models import ActivityLog, User


def record_activity(
    db: Session,
    actor: Optional[User],
    action: str,
    details: str,
    school_id: Optional[int] = None,
) -> None:
    """Persist a real audit event in the activity_logs table."""
    resolved_school_id = school_id
    if resolved_school_id is None and actor is not None:
        resolved_school_id = actor.school_id

    entry = ActivityLog(
        actor_id=actor.id if actor else None,
        school_id=resolved_school_id,
        action=action,
        details=details,
    )
    db.add(entry)
    db.commit()
