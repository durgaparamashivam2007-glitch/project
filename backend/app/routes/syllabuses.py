from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload, selectinload
from starlette.concurrency import run_in_threadpool

from app.config import (
    ALLOWED_CLASSES,
    ALLOWED_MEDIUMS,
    ALLOWED_SUBJECTS,
    BOARD_NAME,
    SYLLABUS_UPLOAD_DIR,
)
from app.database import get_db
from app.models import Syllabus, SyllabusChapter, SyllabusUnit, User
from app.services.activity_service import record_activity
from app.services.auth_service import ensure_school_access, require_roles
from app.services.group_validation import resolve_and_validate_class_group_subject
from app.services.settings_service import get_syllabus_max_upload_mb
from app.services.syllabus_extractor import (
    extract_and_parse_syllabus,
    json_to_topics,
    remove_syllabus_file,
    topics_to_json,
    validate_and_save_syllabus_file,
)

router = APIRouter(prefix="/api/syllabuses", tags=["Syllabus Management"])


class SyllabusChapterIn(BaseModel):
    chapter_number: Optional[str] = Field(default=None, max_length=30)
    chapter_name: str = Field(..., min_length=1, max_length=250)
    topics: list[str] = []


class SyllabusUnitIn(BaseModel):
    unit_number: str = Field(..., min_length=1, max_length=30)
    unit_name: str = Field(..., min_length=1, max_length=250)
    chapters: list[SyllabusChapterIn] = []


class SyllabusUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    raw_text: Optional[str] = None
    units: Optional[list[SyllabusUnitIn]] = None


def _load_syllabus(db: Session, syllabus_id: int) -> Syllabus | None:
    return (
        db.query(Syllabus)
        .options(
            joinedload(Syllabus.school),
            joinedload(Syllabus.uploader),
            selectinload(Syllabus.units).selectinload(SyllabusUnit.chapters),
        )
        .filter(Syllabus.id == syllabus_id)
        .first()
    )


def _serialize_syllabus(
    s: Syllabus,
    include_details: bool = False,
    unit_count_override: Optional[int] = None,
    chapter_count_override: Optional[int] = None,
) -> dict:
    units_out = []
    if include_details:
        total_chapters = 0
        for u in s.units:
            total_chapters += len(u.chapters)
            units_out.append(
                {
                    "id": u.id,
                    "unit_number": u.unit_number,
                    "unit_name": u.unit_name,
                    "order_index": u.order_index,
                    "chapters": [
                        {
                            "id": c.id,
                            "chapter_number": c.chapter_number,
                            "chapter_name": c.chapter_name,
                            "topics": json_to_topics(c.topics_json),
                            "order_index": c.order_index,
                        }
                        for c in u.chapters
                    ],
                }
            )
        u_count = len(s.units)
        c_count = total_chapters
    else:
        u_count = unit_count_override if unit_count_override is not None else 0
        c_count = chapter_count_override if chapter_count_override is not None else 0

    data = {
        "id": s.id,
        "school_id": s.school_id,
        "school_name": s.school.school_name if s.school else "Unknown School",
        "uploaded_by": s.uploaded_by,
        "uploaded_by_name": s.uploader.name if s.uploader else "Unknown User",
        "board_name": s.board_name,
        "class_name": s.class_name,
        "group_id": s.group_id,
        "group_name": s.group_name,
        "subject_id": s.subject_id,
        "medium": s.medium,
        "subject": s.subject,
        "academic_year": s.academic_year,
        "title": s.title,
        "original_filename": s.original_filename,
        "file_type": s.file_type,
        "file_size": s.file_size,
        "extraction_status": s.extraction_status,
        "extraction_error": s.extraction_error,
        "unit_count": u_count,
        "chapter_count": c_count,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
    }
    if include_details:
        data["raw_text"] = s.raw_text or ""
        data["units"] = units_out
    return data


def _persist_parsed_units(db: Session, syllabus_id: int, units) -> None:
    db.query(SyllabusChapter).filter(SyllabusChapter.syllabus_id == syllabus_id).delete(
        synchronize_session=False
    )
    db.query(SyllabusUnit).filter(SyllabusUnit.syllabus_id == syllabus_id).delete(
        synchronize_session=False
    )
    db.flush()

    for u_idx, u in enumerate(units, start=1):
        u_obj = SyllabusUnit(
            syllabus_id=syllabus_id,
            unit_number=str(u.unit_number).strip()[:30],
            unit_name=str(u.unit_name).strip()[:250],
            order_index=u_idx,
        )
        db.add(u_obj)
        db.flush()

        for c_idx, c in enumerate(u.chapters, start=1):
            c_obj = SyllabusChapter(
                syllabus_id=syllabus_id,
                unit_id=u_obj.id,
                chapter_number=str(c.chapter_number).strip()[:30] if c.chapter_number else str(c_idx),
                chapter_name=str(c.chapter_name).strip()[:250],
                topics_json=topics_to_json(c.topics),
                order_index=c_idx,
            )
            db.add(c_obj)


@router.get("/config")
def get_syllabus_upload_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin", "System Administrator")),
):
    max_mb = get_syllabus_max_upload_mb(db)
    return {
        "max_upload_size_mb": max_mb,
        "max_upload_size_bytes": max_mb * 1024 * 1024,
        "allowed_formats": ["PDF", "DOCX", "JPG", "PNG"],
    }


@router.get("")
def list_syllabuses(
    class_name: Optional[str] = None,
    subject: Optional[str] = None,
    group_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    include_details: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    query = db.query(Syllabus).options(
        joinedload(Syllabus.school),
        joinedload(Syllabus.uploader),
    )
    if include_details:
        query = query.options(
            selectinload(Syllabus.units).selectinload(SyllabusUnit.chapters)
        )
    if current_user.role != "Platform Admin":
        if current_user.school_id is None:
            return []
        query = query.filter(Syllabus.school_id == current_user.school_id)
    if class_name:
        query = query.filter(Syllabus.class_name == class_name.strip())
    if group_id is not None:
        query = query.filter(Syllabus.group_id == group_id)
    if subject_id is not None:
        query = query.filter(Syllabus.subject_id == subject_id)
    if subject:
        query = query.filter(func.lower(Syllabus.subject) == subject.strip().lower())

    rows = query.order_by(Syllabus.updated_at.desc(), Syllabus.id.desc()).all()
    if include_details:
        return [_serialize_syllabus(s, include_details=True) for s in rows]

    syl_ids = [s.id for s in rows]
    unit_counts: dict[int, int] = {}
    chapter_counts: dict[int, int] = {}
    if syl_ids:
        unit_counts = dict(
            db.query(SyllabusUnit.syllabus_id, func.count(SyllabusUnit.id))
            .filter(SyllabusUnit.syllabus_id.in_(syl_ids))
            .group_by(SyllabusUnit.syllabus_id)
            .all()
        )
        chapter_counts = dict(
            db.query(SyllabusChapter.syllabus_id, func.count(SyllabusChapter.id))
            .filter(SyllabusChapter.syllabus_id.in_(syl_ids))
            .group_by(SyllabusChapter.syllabus_id)
            .all()
        )

    return [
        _serialize_syllabus(
            s,
            include_details=False,
            unit_count_override=unit_counts.get(s.id, 0),
            chapter_count_override=chapter_counts.get(s.id, 0),
        )
        for s in rows
    ]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_syllabus(
    board_name: str = Form(default=BOARD_NAME),
    class_name: str = Form(...),
    medium: str = Form(default="English"),
    subject: str = Form(...),
    academic_year: str = Form(...),
    title: str = Form(default=""),
    group_id: Optional[str] = Form(default=None),
    subject_id: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    if current_user.school_id is None:
        raise HTTPException(status_code=400, detail="Teacher must belong to a school.")

    c_norm = class_name.strip()
    m_norm = medium.strip()
    if c_norm not in ALLOWED_CLASSES:
        raise HTTPException(status_code=400, detail=f"Invalid class. Allowed: {', '.join(ALLOWED_CLASSES)}.")
    if m_norm not in ALLOWED_MEDIUMS:
        raise HTTPException(status_code=400, detail=f"Invalid medium. Allowed: {', '.join(ALLOWED_MEDIUMS)}.")

    parsed_gid = int(group_id) if group_id and str(group_id).strip().isdigit() else None
    parsed_sid = int(subject_id) if subject_id and str(subject_id).strip().isdigit() else None
    resolved_gid, resolved_gname, resolved_sid, s_norm = resolve_and_validate_class_group_subject(
        db=db,
        school_id=current_user.school_id,
        class_name=c_norm,
        subject_name=subject,
        group_id=parsed_gid,
        subject_id=parsed_sid,
        require_group_for_class_12=(c_norm == "Class 12"),
    )

    saved = await validate_and_save_syllabus_file(file, max_size_mb=get_syllabus_max_upload_mb(db))
    try:
        extraction = await run_in_threadpool(extract_and_parse_syllabus, saved.file_path, saved.file_type)
        syllabus_title = title.strip() or f"{c_norm} {s_norm} Syllabus ({academic_year.strip()})"

        syl = Syllabus(
            school_id=current_user.school_id,
            uploaded_by=current_user.id,
            board_name=board_name.strip() or BOARD_NAME,
            class_name=c_norm,
            group_id=resolved_gid,
            group_name=resolved_gname,
            subject_id=resolved_sid,
            medium=m_norm,
            subject=s_norm,
            academic_year=academic_year.strip(),
            title=syllabus_title[:200],
            original_filename=saved.original_filename,
            stored_filename=saved.stored_filename,
            file_type=saved.file_type,
            file_size=saved.file_size,
            file_path=saved.file_path,
            extraction_status=extraction.status,
            extraction_error=extraction.error,
            raw_text=extraction.raw_text,
        )
        db.add(syl)
        db.flush()

        if extraction.units:
            _persist_parsed_units(db, syl.id, extraction.units)

        db.commit()
    except HTTPException:
        db.rollback()
        remove_syllabus_file(saved.file_path)
        raise
    except Exception as exc:
        db.rollback()
        remove_syllabus_file(saved.file_path)
        raise HTTPException(status_code=500, detail=f"Failed to save syllabus: {exc}") from exc

    record_activity(
        db,
        actor=current_user,
        action="SYLLABUS_UPLOADED",
        details=f"Uploaded syllabus '{syl.title}' ({syl.file_type}, status={syl.extraction_status}).",
        school_id=current_user.school_id,
    )
    loaded = _load_syllabus(db, syl.id)
    return _serialize_syllabus(loaded, include_details=True)


@router.get("/{syllabus_id}")
def get_syllabus(
    syllabus_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    syl = _load_syllabus(db, syllabus_id)
    if syl is None:
        raise HTTPException(status_code=404, detail="Syllabus not found.")
    ensure_school_access(current_user, syl.school_id)
    return _serialize_syllabus(syl, include_details=True)


@router.put("/{syllabus_id}")
def update_syllabus(
    syllabus_id: int,
    payload: SyllabusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    syl = db.query(Syllabus).filter(Syllabus.id == syllabus_id).first()
    if syl is None:
        raise HTTPException(status_code=404, detail="Syllabus not found.")
    ensure_school_access(current_user, syl.school_id)
    if syl.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own uploaded syllabuses.")

    if payload.title is not None:
        cleaned_title = payload.title.strip()
        if not cleaned_title:
            raise HTTPException(status_code=400, detail="Syllabus title cannot be empty.")
        syl.title = cleaned_title[:200]
    if payload.raw_text is not None:
        syl.raw_text = payload.raw_text
    if payload.units is not None:
        _persist_parsed_units(db, syl.id, payload.units)
        syl.extraction_status = "Completed" if payload.units else syl.extraction_status
        syl.extraction_error = None if payload.units else syl.extraction_error

    syl.updated_at = datetime.now(timezone.utc)
    db.commit()

    record_activity(
        db,
        actor=current_user,
        action="SYLLABUS_UPDATED",
        details=f"Updated syllabus '{syl.title}' structure/details.",
        school_id=syl.school_id,
    )
    loaded = _load_syllabus(db, syllabus_id)
    return _serialize_syllabus(loaded, include_details=True)


@router.post("/{syllabus_id}/replace")
async def replace_syllabus_file(
    syllabus_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher")),
):
    syl = db.query(Syllabus).filter(Syllabus.id == syllabus_id).first()
    if syl is None:
        raise HTTPException(status_code=404, detail="Syllabus not found.")
    ensure_school_access(current_user, syl.school_id)
    if syl.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="You can only replace your own uploaded syllabus.")

    old_path = syl.file_path
    saved = await validate_and_save_syllabus_file(file, max_size_mb=get_syllabus_max_upload_mb(db))
    try:
        extraction = await run_in_threadpool(extract_and_parse_syllabus, saved.file_path, saved.file_type)
        syl.original_filename = saved.original_filename
        syl.stored_filename = saved.stored_filename
        syl.file_type = saved.file_type
        syl.file_size = saved.file_size
        syl.file_path = saved.file_path
        syl.extraction_status = extraction.status
        syl.extraction_error = extraction.error
        syl.raw_text = extraction.raw_text
        syl.updated_at = datetime.now(timezone.utc)
        _persist_parsed_units(db, syl.id, extraction.units)
        db.commit()
    except Exception as exc:
        db.rollback()
        remove_syllabus_file(saved.file_path)
        raise HTTPException(status_code=500, detail=f"Failed to replace syllabus: {exc}") from exc

    remove_syllabus_file(old_path)
    loaded = _load_syllabus(db, syllabus_id)
    return _serialize_syllabus(loaded, include_details=True)


@router.get("/{syllabus_id}/download")
def download_syllabus(
    syllabus_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "HOD", "School Admin", "Platform Admin")),
):
    syl = db.query(Syllabus).filter(Syllabus.id == syllabus_id).first()
    if syl is None:
        raise HTTPException(status_code=404, detail="Syllabus not found.")
    ensure_school_access(current_user, syl.school_id)

    path = Path(syl.file_path).resolve()
    if SYLLABUS_UPLOAD_DIR not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Original syllabus file missing on disk.")

    media_map = {
        "PDF": "application/pdf",
        "DOCX": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "JPG": "image/jpeg",
        "PNG": "image/png",
    }
    return FileResponse(
        path=str(path),
        filename=syl.original_filename,
        media_type=media_map.get(syl.file_type, "application/octet-stream"),
    )


@router.delete("/{syllabus_id}")
def delete_syllabus(
    syllabus_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Teacher", "Platform Admin")),
):
    syl = db.query(Syllabus).filter(Syllabus.id == syllabus_id).first()
    if syl is None:
        raise HTTPException(status_code=404, detail="Syllabus not found.")
    ensure_school_access(current_user, syl.school_id)
    if current_user.role == "Teacher" and syl.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own syllabuses.")

    title = syl.title
    file_path = syl.file_path
    school_id = syl.school_id
    db.delete(syl)
    db.commit()
    remove_syllabus_file(file_path)

    record_activity(
        db,
        actor=current_user,
        action="SYLLABUS_DELETED",
        details=f"Deleted syllabus '{title}' (#{syllabus_id}).",
        school_id=school_id,
    )
    return {"message": f"Syllabus '{title}' deleted successfully."}
