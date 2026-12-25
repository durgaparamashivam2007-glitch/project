import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.config import ISSUE_SCREENSHOTS_DIR, MAX_FILE_SIZE_BYTES
from app.database import check_db_connection, get_db
from app.models import (
    School,
    SystemAnnouncement,
    SystemErrorLog,
    SystemFeedback,
    SystemIssue,
    SystemNotification,
    User,
)
from app.services.activity_service import record_activity
from app.services.auth_service import get_current_user, require_roles
from app.services.file_validation import detect_actual_file_type

router = APIRouter(prefix="/api", tags=["System Administrator & Support"])

VALID_PRIORITIES = {"Low", "Medium", "High", "Critical"}
VALID_ISSUE_STATUSES = {"New", "In Progress", "Resolved"}
VALID_FEEDBACK_STATUSES = {"Pending", "Reviewed", "Planned", "Closed"}
VALID_ANNOUNCEMENT_TYPES = {"Update", "Maintenance", "Critical"}


class IssueUpdateRequest(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    admin_response: Optional[str] = Field(default=None, max_length=2000)


class FeedbackCreateRequest(BaseModel):
    subject: str = Field(..., min_length=3, max_length=200)
    message: str = Field(..., min_length=5, max_length=3000)
    category: str = Field(default="Suggestion", max_length=80)


class FeedbackUpdateRequest(BaseModel):
    status: Optional[str] = None
    admin_reply: Optional[str] = Field(default=None, max_length=2000)


class AnnouncementCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    message: str = Field(..., min_length=5, max_length=3000)
    announcement_type: str = Field(default="Update")


def _notify_users_by_role(
    db: Session,
    role_name: str,
    title: str,
    message: str,
    notification_type: str,
    reference_type: str,
    reference_id: int,
) -> None:
    recipients = db.query(User).filter(User.role == role_name).all()
    for user in recipients:
        db.add(
            SystemNotification(
                recipient_id=user.id,
                title=title,
                message=message,
                notification_type=notification_type,
                reference_type=reference_type,
                reference_id=reference_id,
            )
        )


def _serialize_issue(issue: SystemIssue) -> dict:
    return {
        "id": issue.id,
        "title": issue.title,
        "description": issue.description,
        "category": issue.category,
        "priority": issue.priority,
        "status": issue.status,
        "has_screenshot": bool(issue.screenshot_path),
        "screenshot_filename": issue.screenshot_filename,
        "admin_response": issue.admin_response,
        "reported_by_name": issue.reporter.name if issue.reporter else "Unknown",
        "reported_by_email": issue.reporter.email if issue.reporter else None,
        "resolved_by_name": issue.resolver.name if issue.resolver else None,
        "resolved_at": issue.resolved_at,
        "created_at": issue.created_at,
        "updated_at": issue.updated_at,
    }


def _serialize_feedback(fb: SystemFeedback) -> dict:
    return {
        "id": fb.id,
        "subject": fb.subject,
        "message": fb.message,
        "category": fb.category,
        "status": fb.status,
        "admin_reply": fb.admin_reply,
        "submitted_by_name": fb.submitter.name if fb.submitter else "Unknown",
        "replied_by_name": fb.replier.name if fb.replier else None,
        "replied_at": fb.replied_at,
        "created_at": fb.created_at,
        "updated_at": fb.updated_at,
    }


@router.get("/sysadmin/overview")
def sysadmin_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator")),
):
    issues = db.query(SystemIssue).all()
    feedback = db.query(SystemFeedback).all()
    recent_errors = (
        db.query(SystemErrorLog)
        .order_by(SystemErrorLog.created_at.desc(), SystemErrorLog.id.desc())
        .limit(10)
        .all()
    )
    return {
        "total_users": db.query(User).count(),
        "total_schools": db.query(School).count(),
        "total_issues": len(issues),
        "new_issues": sum(1 for i in issues if i.status == "New"),
        "in_progress_issues": sum(1 for i in issues if i.status == "In Progress"),
        "resolved_issues": sum(1 for i in issues if i.status == "Resolved"),
        "pending_feedback": sum(1 for f in feedback if f.status == "Pending"),
        "total_feedback": len(feedback),
        "database": check_db_connection(),
        "recent_errors": [
            {
                "id": e.id,
                "method": e.method,
                "path": e.path,
                "status_code": e.status_code,
                "error_type": e.error_type,
                "message": e.message,
                "created_at": e.created_at,
            }
            for e in recent_errors
        ],
    }


@router.get("/sysadmin/errors")
def list_system_errors(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator")),
):
    logs = (
        db.query(SystemErrorLog)
        .order_by(SystemErrorLog.created_at.desc(), SystemErrorLog.id.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": e.id,
            "method": e.method,
            "path": e.path,
            "status_code": e.status_code,
            "error_type": e.error_type,
            "message": e.message,
            "traceback_text": e.traceback_text,
            "user_id": e.user_id,
            "created_at": e.created_at,
        }
        for e in logs
    ]


@router.post("/issues", status_code=status.HTTP_201_CREATED)
async def report_issue(
    title: str = Form(...),
    description: str = Form(...),
    category: str = Form(default="Bug"),
    priority: str = Form(default="Medium"),
    screenshot: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "System Administrator")),
):
    if len(title.strip()) < 3 or len(description.strip()) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Issue title (min 3 chars) and description (min 5 chars) are required.",
        )

    prio = priority.strip()
    if prio not in VALID_PRIORITIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid priority. Allowed: {', '.join(sorted(VALID_PRIORITIES))}.",
        )

    saved_path: Optional[str] = None
    safe_name: Optional[str] = None
    if screenshot is not None and screenshot.filename:
        data = await screenshot.read()
        if len(data) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Screenshot exceeds maximum file size limit (20 MB).",
            )
        actual_type = detect_actual_file_type(data[:16])
        if actual_type not in {"PNG", "JPG"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Issue screenshot must be a valid PNG or JPG image.",
            )
        ext = "png" if actual_type == "PNG" else "jpg"
        ISSUE_SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}.{ext}"
        target = (ISSUE_SCREENSHOTS_DIR / stored_name).resolve()
        if ISSUE_SCREENSHOTS_DIR not in target.parents:
            raise HTTPException(status_code=400, detail="Invalid screenshot path.")
        target.write_bytes(data)
        saved_path = str(target)
        safe_name = os.path.basename(screenshot.filename)[:180]
        await screenshot.close()

    issue = SystemIssue(
        reported_by=current_user.id,
        title=title.strip(),
        description=description.strip(),
        category=category.strip() or "Bug",
        priority=prio,
        status="New",
        screenshot_filename=safe_name,
        screenshot_path=saved_path,
    )
    db.add(issue)
    db.flush()

    _notify_users_by_role(
        db,
        role_name="System Administrator",
        title=f"[{prio}] New Issue Reported: {issue.title}",
        message=f"Reported by {current_user.name}: {issue.description[:200]}",
        notification_type="Issue",
        reference_type="issue",
        reference_id=issue.id,
    )
    db.commit()
    db.refresh(issue)

    record_activity(
        db,
        actor=current_user,
        action="ISSUE_REPORTED",
        details=f"Reported issue #{issue.id} ({issue.priority}): {issue.title}",
        school_id=None,
    )
    loaded = (
        db.query(SystemIssue)
        .options(joinedload(SystemIssue.reporter), joinedload(SystemIssue.resolver))
        .filter(SystemIssue.id == issue.id)
        .first()
    )
    return _serialize_issue(loaded)


@router.get("/issues")
def list_issues(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator", "Platform Admin")),
):
    query = db.query(SystemIssue).options(
        joinedload(SystemIssue.reporter), joinedload(SystemIssue.resolver)
    )
    if current_user.role == "Platform Admin":
        query = query.filter(SystemIssue.reported_by == current_user.id)
    issues = query.order_by(SystemIssue.created_at.desc(), SystemIssue.id.desc()).all()
    return [_serialize_issue(i) for i in issues]


@router.get("/issues/{issue_id}/screenshot")
def get_issue_screenshot(
    issue_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator", "Platform Admin")),
):
    issue = db.query(SystemIssue).filter(SystemIssue.id == issue_id).first()
    if issue is None or not issue.screenshot_path:
        raise HTTPException(status_code=404, detail="Screenshot not found.")
    if current_user.role == "Platform Admin" and issue.reported_by != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")

    path = Path(issue.screenshot_path).resolve()
    if ISSUE_SCREENSHOTS_DIR not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Screenshot file missing on server.")

    media_type = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return FileResponse(path=str(path), media_type=media_type)


@router.put("/issues/{issue_id}")
def update_issue(
    issue_id: int,
    payload: IssueUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator")),
):
    issue = (
        db.query(SystemIssue)
        .options(joinedload(SystemIssue.reporter), joinedload(SystemIssue.resolver))
        .filter(SystemIssue.id == issue_id)
        .first()
    )
    if issue is None:
        raise HTTPException(status_code=404, detail="Issue not found.")

    if payload.priority is not None:
        if payload.priority not in VALID_PRIORITIES:
            raise HTTPException(status_code=400, detail="Invalid priority value.")
        issue.priority = payload.priority

    if payload.admin_response is not None:
        issue.admin_response = payload.admin_response.strip()

    now = datetime.now(timezone.utc)
    status_changed_to_resolved = False
    if payload.status is not None:
        if payload.status not in VALID_ISSUE_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid issue status.")
        if payload.status == "Resolved" and issue.status != "Resolved":
            issue.resolved_by = current_user.id
            issue.resolved_at = now
            status_changed_to_resolved = True
        issue.status = payload.status

    issue.updated_at = now

    if issue.reported_by:
        notif_title = (
            f"Issue Resolved: {issue.title}"
            if status_changed_to_resolved
            else f"Issue Updated ({issue.status}): {issue.title}"
        )
        notif_msg = issue.admin_response or f"Status updated to {issue.status}."
        db.add(
            SystemNotification(
                recipient_id=issue.reported_by,
                title=notif_title,
                message=notif_msg,
                notification_type="Issue Resolved" if status_changed_to_resolved else "Issue Update",
                reference_type="issue",
                reference_id=issue.id,
            )
        )

    db.commit()
    db.refresh(issue)
    record_activity(
        db,
        actor=current_user,
        action="ISSUE_UPDATED",
        details=f"Updated issue #{issue.id} status to '{issue.status}'.",
        school_id=None,
    )
    return _serialize_issue(issue)


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "System Administrator")),
):
    fb = SystemFeedback(
        submitted_by=current_user.id,
        subject=payload.subject.strip(),
        message=payload.message.strip(),
        category=payload.category.strip() or "Suggestion",
        status="Pending",
    )
    db.add(fb)
    db.flush()
    _notify_users_by_role(
        db,
        role_name="System Administrator",
        title=f"New Feedback: {fb.subject}",
        message=f"From {current_user.name}: {fb.message[:200]}",
        notification_type="Feedback",
        reference_type="feedback",
        reference_id=fb.id,
    )
    db.commit()
    loaded = (
        db.query(SystemFeedback)
        .options(joinedload(SystemFeedback.submitter), joinedload(SystemFeedback.replier))
        .filter(SystemFeedback.id == fb.id)
        .first()
    )
    return _serialize_feedback(loaded)


@router.get("/feedback")
def list_feedback(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator", "Platform Admin")),
):
    query = db.query(SystemFeedback).options(
        joinedload(SystemFeedback.submitter), joinedload(SystemFeedback.replier)
    )
    if current_user.role == "Platform Admin":
        query = query.filter(SystemFeedback.submitted_by == current_user.id)
    rows = query.order_by(SystemFeedback.created_at.desc(), SystemFeedback.id.desc()).all()
    return [_serialize_feedback(f) for f in rows]


@router.put("/feedback/{feedback_id}")
def reply_feedback(
    feedback_id: int,
    payload: FeedbackUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator")),
):
    fb = (
        db.query(SystemFeedback)
        .options(joinedload(SystemFeedback.submitter), joinedload(SystemFeedback.replier))
        .filter(SystemFeedback.id == feedback_id)
        .first()
    )
    if fb is None:
        raise HTTPException(status_code=404, detail="Feedback not found.")

    if payload.status is not None:
        if payload.status not in VALID_FEEDBACK_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid feedback status.")
        fb.status = payload.status

    now = datetime.now(timezone.utc)
    if payload.admin_reply is not None:
        fb.admin_reply = payload.admin_reply.strip()
        fb.replied_by = current_user.id
        fb.replied_at = now
    fb.updated_at = now

    if fb.submitted_by:
        db.add(
            SystemNotification(
                recipient_id=fb.submitted_by,
                title=f"Feedback Reply: {fb.subject}",
                message=fb.admin_reply or f"Status changed to {fb.status}.",
                notification_type="Feedback Reply",
                reference_type="feedback",
                reference_id=fb.id,
            )
        )

    db.commit()
    db.refresh(fb)
    return _serialize_feedback(fb)


@router.post("/announcements", status_code=status.HTTP_201_CREATED)
def create_announcement(
    payload: AnnouncementCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator")),
):
    a_type = payload.announcement_type.strip()
    if a_type not in VALID_ANNOUNCEMENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid announcement type. Allowed: {', '.join(sorted(VALID_ANNOUNCEMENT_TYPES))}.",
        )

    ann = SystemAnnouncement(
        created_by=current_user.id,
        title=payload.title.strip(),
        message=payload.message.strip(),
        announcement_type=a_type,
        is_active=True,
    )
    db.add(ann)
    db.flush()

    _notify_users_by_role(
        db,
        role_name="Platform Admin",
        title=f"[{a_type}] {ann.title}",
        message=ann.message,
        notification_type="Announcement",
        reference_type="announcement",
        reference_id=ann.id,
    )
    db.commit()
    db.refresh(ann)
    return {
        "id": ann.id,
        "title": ann.title,
        "message": ann.message,
        "announcement_type": ann.announcement_type,
        "is_active": ann.is_active,
        "created_by_name": current_user.name,
        "created_at": ann.created_at,
    }


@router.get("/announcements")
def list_announcements(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(SystemAnnouncement)
        .options(joinedload(SystemAnnouncement.creator))
        .filter(SystemAnnouncement.is_active.is_(True))
        .order_by(SystemAnnouncement.created_at.desc(), SystemAnnouncement.id.desc())
        .all()
    )
    return [
        {
            "id": a.id,
            "title": a.title,
            "message": a.message,
            "announcement_type": a.announcement_type,
            "is_active": a.is_active,
            "created_by_name": a.creator.name if a.creator else "System Administrator",
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.get("/notifications")
def list_my_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(SystemNotification)
        .filter(SystemNotification.recipient_id == current_user.id)
        .order_by(SystemNotification.created_at.desc(), SystemNotification.id.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "notification_type": n.notification_type,
            "reference_type": n.reference_type,
            "reference_id": n.reference_id,
            "is_read": bool(n.is_read),
            "created_at": n.created_at,
        }
        for n in rows
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notif = (
        db.query(SystemNotification)
        .filter(
            SystemNotification.id == notification_id,
            SystemNotification.recipient_id == current_user.id,
        )
        .first()
    )
    if notif is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"ok": True}


# =====================================================================
# System Administrator Runtime Configuration (e.g. Syllabus Upload Size)
# =====================================================================
class SystemSettingsUpdateRequest(BaseModel):
    syllabus_max_upload_mb: int = Field(..., ge=1, le=500)


@router.get("/sysadmin/settings")
def get_sysadmin_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator")),
):
    from app.services.settings_service import get_all_system_settings

    return get_all_system_settings(db)


@router.put("/sysadmin/settings")
def update_sysadmin_settings(
    payload: SystemSettingsUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("System Administrator")),
):
    from app.services.settings_service import set_syllabus_max_upload_mb

    try:
        updated = set_syllabus_max_upload_mb(
            db,
            max_mb=payload.syllabus_max_upload_mb,
            actor_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    record_activity(
        db,
        actor=current_user,
        action="SYSTEM_SETTINGS_UPDATED",
        details=(
            f"Updated maximum syllabus upload size to "
            f"{updated['syllabus_max_upload_mb']} MB."
        ),
        school_id=None,
    )
    return updated
