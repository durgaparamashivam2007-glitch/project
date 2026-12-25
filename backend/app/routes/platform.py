from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.config import MAX_PARTICIPATING_SCHOOLS, USER_ROLES
from app.database import check_db_connection, get_db
from app.models import ActivityLog, QuestionPaper, School, SchoolSharingPolicy, User
from app.routes.auth import serialize_user
from app.routes.papers import compute_stats
from app.schemas import (
    ActivityLogOut,
    PlatformOverviewOut,
    SchoolAdminOverviewOut,
    SchoolCreateRequest,
    SchoolOut,
    SchoolPaperSummaryOut,
    SchoolSharingUpdateRequest,
    SchoolUpdateRequest,
    UserCreateRequest,
    UserOut,
    UserUpdateRequest,
)
from app.services.activity_service import record_activity
from app.services.auth_service import get_current_user, hash_password, require_roles

router = APIRouter(prefix="/api", tags=["Platform & Governance"])


def serialize_school(school: School, db: Session) -> SchoolOut:
    user_count = db.query(User).filter(User.school_id == school.id).count()
    paper_count = db.query(QuestionPaper).filter(QuestionPaper.school_id == school.id).count()
    sharing_enabled = bool(school.sharing_policy.sharing_enabled) if school.sharing_policy else False
    return SchoolOut(
        id=school.id,
        school_name=school.school_name,
        created_at=school.created_at,
        sharing_enabled=sharing_enabled,
        user_count=user_count,
        paper_count=paper_count,
    )


@router.get("/health")
def health_check():
    db_status = check_db_connection()
    return {
        "status": "ok" if db_status["connected"] else "degraded",
        "service": "PS07 Board Question Paper Digitisation API",
        "database": db_status,
    }


@router.get("/platform/overview", response_model=PlatformOverviewOut)
def get_platform_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin")),
):
    schools = (
        db.query(School)
        .options(joinedload(School.sharing_policy))
        .order_by(School.id.asc())
        .limit(MAX_PARTICIPATING_SCHOOLS)
        .all()
    )
    all_papers = db.query(QuestionPaper).all()
    total_users = db.query(User).count()

    schools_summary = []
    for school in schools:
        school_papers = [p for p in all_papers if p.school_id == school.id]
        user_count = db.query(User).filter(User.school_id == school.id).count()
        schools_summary.append(
            SchoolPaperSummaryOut(
                school_id=school.id,
                school_name=school.school_name,
                sharing_enabled=bool(school.sharing_policy.sharing_enabled)
                if school.sharing_policy
                else False,
                user_count=user_count,
                total_papers=len(school_papers),
                uploaded_count=sum(1 for p in school_papers if p.status == "Uploaded"),
                processing_count=sum(1 for p in school_papers if p.status == "Processing"),
                in_review_count=sum(1 for p in school_papers if p.status == "In review"),
                approved_count=sum(1 for p in school_papers if p.status == "Approved"),
                rejected_count=sum(1 for p in school_papers if p.status == "Rejected"),
            )
        )

    return PlatformOverviewOut(
        total_schools=len(schools),
        max_schools=MAX_PARTICIPATING_SCHOOLS,
        total_users=total_users,
        paper_stats=compute_stats(all_papers),
        schools_summary=schools_summary,
    )


@router.get("/school-admin/overview", response_model=SchoolAdminOverviewOut)
def get_school_admin_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("School Admin")),
):
    if current_user.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="School Admin account is not assigned to any school.",
        )

    school = (
        db.query(School)
        .options(joinedload(School.sharing_policy))
        .filter(School.id == current_user.school_id)
        .first()
    )
    if school is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned school not found.",
        )

    school_users = db.query(User).filter(User.school_id == school.id).all()
    school_papers = db.query(QuestionPaper).filter(QuestionPaper.school_id == school.id).all()

    return SchoolAdminOverviewOut(
        school_id=school.id,
        school_name=school.school_name,
        sharing_enabled=bool(school.sharing_policy.sharing_enabled)
        if school.sharing_policy
        else False,
        teacher_count=sum(1 for u in school_users if u.role == "Teacher"),
        hod_count=sum(1 for u in school_users if u.role == "HOD"),
        school_admin_count=sum(1 for u in school_users if u.role == "School Admin"),
        paper_stats=compute_stats(school_papers),
    )


@router.get("/schools", response_model=list[SchoolOut])
def list_schools(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "Platform Admin":
        schools = (
            db.query(School)
            .options(joinedload(School.sharing_policy))
            .order_by(School.id.asc())
            .limit(MAX_PARTICIPATING_SCHOOLS)
            .all()
        )
        return [serialize_school(s, db) for s in schools]

    if current_user.school_id is None:
        return []

    schools = (
        db.query(School)
        .options(joinedload(School.sharing_policy))
        .filter(School.id == current_user.school_id)
        .all()
    )
    return [serialize_school(s, db) for s in schools]


@router.post("/schools", response_model=SchoolOut, status_code=status.HTTP_201_CREATED)
def create_school(
    payload: SchoolCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin")),
):
    name = payload.school_name.strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="School name is required.",
        )

    existing_count = db.query(School).count()
    if existing_count >= MAX_PARTICIPATING_SCHOOLS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum participating schools limit ({MAX_PARTICIPATING_SCHOOLS}) reached.",
        )

    duplicate = (
        db.query(School)
        .filter(func.lower(School.school_name) == name.lower())
        .first()
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A school with this name already exists.",
        )

    school = School(school_name=name)
    db.add(school)
    db.flush()
    db.add(
        SchoolSharingPolicy(
            school_id=school.id,
            sharing_enabled=False,
            updated_by=current_user.id,
        )
    )
    db.commit()
    db.refresh(school)

    record_activity(
        db,
        actor=current_user,
        action="SCHOOL_CREATED",
        details=f"Registered participating school '{school.school_name}'.",
        school_id=school.id,
    )
    return serialize_school(school, db)


@router.put("/schools/{school_id}", response_model=SchoolOut)
def update_school(
    school_id: int,
    payload: SchoolUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin")),
):
    school = (
        db.query(School)
        .options(joinedload(School.sharing_policy))
        .filter(School.id == school_id)
        .first()
    )
    if school is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="School not found.")

    new_name = payload.school_name.strip()
    duplicate = (
        db.query(School)
        .filter(func.lower(School.school_name) == new_name.lower(), School.id != school_id)
        .first()
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another school already uses this name.",
        )

    old_name = school.school_name
    school.school_name = new_name
    db.commit()
    db.refresh(school)

    record_activity(
        db,
        actor=current_user,
        action="SCHOOL_UPDATED",
        details=f"Renamed school '{old_name}' to '{new_name}'.",
        school_id=school.id,
    )
    return serialize_school(school, db)


@router.put("/schools/{school_id}/sharing", response_model=SchoolOut)
def update_school_sharing(
    school_id: int,
    payload: SchoolSharingUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin")),
):
    school = (
        db.query(School)
        .options(joinedload(School.sharing_policy))
        .filter(School.id == school_id)
        .first()
    )
    if school is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="School not found.")

    policy = school.sharing_policy
    if policy is None:
        policy = SchoolSharingPolicy(
            school_id=school.id,
            sharing_enabled=payload.sharing_enabled,
            updated_by=current_user.id,
            updated_at=datetime.now(timezone.utc),
        )
        db.add(policy)
    else:
        policy.sharing_enabled = payload.sharing_enabled
        policy.updated_by = current_user.id
        policy.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(school)

    state_label = "enabled" if payload.sharing_enabled else "disabled"
    record_activity(
        db,
        actor=current_user,
        action="SHARING_UPDATED",
        details=f"Question sharing {state_label} for '{school.school_name}'.",
        school_id=school.id,
    )
    return serialize_school(school, db)


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "School Admin")),
):
    if current_user.role == "Platform Admin":
        users = (
            db.query(User)
            .options(joinedload(User.school))
            .filter(User.role != "System Administrator")
            .order_by(User.id.asc())
            .all()
        )
        return [serialize_user(u) for u in users]

    if current_user.school_id is None:
        return []

    users = (
        db.query(User)
        .options(joinedload(User.school))
        .filter(
            User.school_id == current_user.school_id,
            User.role.in_(["Teacher", "HOD", "School Admin"]),
        )
        .order_by(User.id.asc())
        .all()
    )
    return [serialize_user(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "School Admin")),
):
    target_role = payload.role.strip()
    if target_role not in USER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Allowed roles: {', '.join(USER_ROLES)}.",
        )

    target_school_id = payload.school_id

    if current_user.role == "School Admin":
        if target_role not in {"Teacher", "HOD"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="School Admins can only create Teacher and HOD accounts.",
            )
        if current_user.school_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="School Admin has no assigned school.",
            )
        if target_school_id is not None and target_school_id != current_user.school_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="School Admins can only create users within their own school.",
            )
        target_school_id = current_user.school_id
    else:
        if target_role == "System Administrator":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Platform Admins cannot create System Administrator accounts.",
            )
        if target_role == "Platform Admin":
            target_school_id = None
        else:
            if target_school_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"A participating school must be assigned for role '{target_role}'.",
                )
            school = db.query(School).filter(School.id == target_school_id).first()
            if school is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Assigned school was not found.",
                )

    email_norm = payload.email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == email_norm).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    new_user = User(
        name=payload.name.strip(),
        email=email_norm,
        password_hash=hash_password(payload.password),
        role=target_role,
        school_id=target_school_id,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    loaded = (
        db.query(User)
        .options(joinedload(User.school))
        .filter(User.id == new_user.id)
        .first()
    )

    record_activity(
        db,
        actor=current_user,
        action="USER_CREATED",
        details=f"Created user '{loaded.name}' ({loaded.email}) with role {loaded.role}.",
        school_id=loaded.school_id,
    )
    return serialize_user(loaded)


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "School Admin")),
):
    target_user = (
        db.query(User)
        .options(joinedload(User.school))
        .filter(User.id == user_id)
        .first()
    )
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target_user.role == "System Administrator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="System Administrator accounts cannot be modified through Platform Admin endpoints.",
        )

    if current_user.role == "School Admin":
        if target_user.school_id != current_user.school_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: cannot modify users outside your school.",
            )
        if target_user.role not in {"Teacher", "HOD"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="School Admins can only modify Teacher and HOD accounts.",
            )
        if payload.role is not None and payload.role.strip() not in {"Teacher", "HOD"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="School Admins can only assign Teacher or HOD roles.",
            )

    if payload.name is not None and payload.name.strip():
        target_user.name = payload.name.strip()

    if payload.role is not None:
        new_role = payload.role.strip()
        if new_role not in USER_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role. Allowed roles: {', '.join(USER_ROLES)}.",
            )
        if new_role == "System Administrator":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot assign the System Administrator role via this endpoint.",
            )
        target_user.role = new_role
        if new_role == "Platform Admin":
            target_user.school_id = None

    if current_user.role == "Platform Admin" and payload.school_id is not None:
        if target_user.role != "Platform Admin":
            school = db.query(School).filter(School.id == payload.school_id).first()
            if school is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="School not found."
                )
            target_user.school_id = payload.school_id

    db.commit()
    db.refresh(target_user)
    loaded = (
        db.query(User)
        .options(joinedload(User.school))
        .filter(User.id == target_user.id)
        .first()
    )

    record_activity(
        db,
        actor=current_user,
        action="USER_UPDATED",
        details=f"Updated user '{loaded.name}' ({loaded.role}).",
        school_id=loaded.school_id,
    )
    return serialize_user(loaded)


@router.get("/activity-logs", response_model=list[ActivityLogOut])
def list_activity_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("Platform Admin", "School Admin")),
):
    query = db.query(ActivityLog).options(
        joinedload(ActivityLog.actor), joinedload(ActivityLog.school)
    )

    if current_user.role == "School Admin":
        if current_user.school_id is None:
            return []
        query = query.filter(ActivityLog.school_id == current_user.school_id)

    logs = query.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(100).all()
    return [
        ActivityLogOut(
            id=log.id,
            actor_id=log.actor_id,
            actor_name=log.actor.name if log.actor else "System",
            actor_role=log.actor.role if log.actor else None,
            school_id=log.school_id,
            school_name=log.school.school_name if log.school else "Platform-Wide",
            action=log.action,
            details=log.details,
            created_at=log.created_at,
        )
        for log in logs
    ]
