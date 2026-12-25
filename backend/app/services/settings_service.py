from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import (
    DEFAULT_SYLLABUS_MAX_FILE_SIZE_MB,
    MAX_SYLLABUS_CONFIG_CEILING_MB,
    MIN_SYLLABUS_MAX_FILE_SIZE_MB,
)
from app.models import SystemSetting

SYLLABUS_MAX_UPLOAD_KEY = "syllabus_max_upload_mb"


def get_syllabus_max_upload_mb(db: Session) -> int:
    """Return the centrally configured maximum syllabus upload size in MB (default: 50 MB)."""
    row = (
        db.query(SystemSetting)
        .filter(SystemSetting.key == SYLLABUS_MAX_UPLOAD_KEY)
        .first()
    )
    if row is None:
        return DEFAULT_SYLLABUS_MAX_FILE_SIZE_MB
    try:
        val = int(row.value)
        if MIN_SYLLABUS_MAX_FILE_SIZE_MB <= val <= MAX_SYLLABUS_CONFIG_CEILING_MB:
            return val
    except (TypeError, ValueError):
        pass
    return DEFAULT_SYLLABUS_MAX_FILE_SIZE_MB


def get_syllabus_max_upload_bytes(db: Session) -> int:
    return get_syllabus_max_upload_mb(db) * 1024 * 1024


def set_syllabus_max_upload_mb(
    db: Session,
    max_mb: int,
    actor_id: Optional[int] = None,
) -> dict:
    """Persist a new maximum syllabus upload size (MB) in system_settings."""
    if max_mb < MIN_SYLLABUS_MAX_FILE_SIZE_MB or max_mb > MAX_SYLLABUS_CONFIG_CEILING_MB:
        raise ValueError(
            f"Maximum syllabus upload size must be between "
            f"{MIN_SYLLABUS_MAX_FILE_SIZE_MB} MB and {MAX_SYLLABUS_CONFIG_CEILING_MB} MB."
        )

    now = datetime.now(timezone.utc)
    row = (
        db.query(SystemSetting)
        .filter(SystemSetting.key == SYLLABUS_MAX_UPLOAD_KEY)
        .first()
    )
    if row is None:
        row = SystemSetting(
            key=SYLLABUS_MAX_UPLOAD_KEY,
            value=str(max_mb),
            description="Maximum allowed file size (in MB) for Teacher syllabus uploads.",
            updated_by=actor_id,
            updated_at=now,
        )
        db.add(row)
    else:
        row.value = str(max_mb)
        row.updated_by = actor_id
        row.updated_at = now

    db.commit()
    db.refresh(row)
    return {
        "syllabus_max_upload_mb": int(row.value),
        "syllabus_max_upload_bytes": int(row.value) * 1024 * 1024,
        "min_allowed_mb": MIN_SYLLABUS_MAX_FILE_SIZE_MB,
        "max_allowed_mb": MAX_SYLLABUS_CONFIG_CEILING_MB,
        "updated_at": row.updated_at,
    }


def get_all_system_settings(db: Session) -> dict:
    max_mb = get_syllabus_max_upload_mb(db)
    row = (
        db.query(SystemSetting)
        .filter(SystemSetting.key == SYLLABUS_MAX_UPLOAD_KEY)
        .first()
    )
    return {
        "syllabus_max_upload_mb": max_mb,
        "syllabus_max_upload_bytes": max_mb * 1024 * 1024,
        "default_syllabus_max_upload_mb": DEFAULT_SYLLABUS_MAX_FILE_SIZE_MB,
        "min_allowed_mb": MIN_SYLLABUS_MAX_FILE_SIZE_MB,
        "max_allowed_mb": MAX_SYLLABUS_CONFIG_CEILING_MB,
        "updated_at": row.updated_at if row else None,
    }
