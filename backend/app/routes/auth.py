from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, LoginResponse, UserOut
from app.services.activity_service import record_activity
from app.services.auth_service import create_access_token, get_current_user, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        school_id=user.school_id,
        school_name=user.school.school_name if user.school else None,
        created_at=user.created_at,
    )


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()
    if not identifier or not payload.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email/Username and password are required.",
        )

    user = (
        db.query(User)
        .options(joinedload(User.school))
        .filter(func.lower(User.email) == identifier.lower())
        .first()
    )

    if user is None:
        matches = (
            db.query(User)
            .options(joinedload(User.school))
            .filter(func.lower(User.name) == identifier.lower())
            .all()
        )
        if len(matches) == 1:
            user = matches[0]

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password.",
        )

    token = create_access_token(user)
    record_activity(
        db,
        actor=user,
        action="LOGIN",
        details=f"{user.name} ({user.role}) signed in.",
        school_id=user.school_id,
    )
    return LoginResponse(
        access_token=token,
        token_type="bearer",
        user=serialize_user(user),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return serialize_user(current_user)
