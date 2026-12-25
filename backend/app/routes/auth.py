import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, LoginResponse, UserOut
from app.services.activity_service import record_activity
from app.services.auth_service import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication & Profile"])

PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,25}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ProfileUpdateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    phone_number: str = Field(default="", max_length=30)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class EmailChangeRequest(BaseModel):
    new_email: str = Field(..., min_length=5, max_length=255)
    current_password: str = Field(..., min_length=1, max_length=128)


class EmailVerifyRequest(BaseModel):
    token: str = Field(..., min_length=6, max_length=128)


def serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        phone_number=user.phone_number,
        pending_email=user.pending_email,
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


@router.put("/me", response_model=UserOut)
def update_my_profile(
    payload: ProfileUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cleaned_name = payload.name.strip()
    if len(cleaned_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Full name must be at least 2 characters.",
        )

    cleaned_phone = payload.phone_number.strip()
    if cleaned_phone and not PHONE_RE.match(cleaned_phone):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid phone number (digits, +, -, spaces).",
        )

    user = (
        db.query(User)
        .options(joinedload(User.school))
        .filter(User.id == current_user.id)
        .first()
    )
    user.name = cleaned_name
    user.phone_number = cleaned_phone or None
    db.commit()
    db.refresh(user)

    record_activity(
        db,
        actor=user,
        action="PROFILE_UPDATED",
        details=f"{user.name} updated their profile details.",
        school_id=user.school_id,
    )
    return serialize_user(user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == current_user.id).first()
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    if payload.new_password == payload.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )

    user.password_hash = hash_password(payload.new_password)
    db.commit()

    record_activity(
        db,
        actor=user,
        action="PASSWORD_CHANGED",
        details=f"{user.name} changed their account password.",
        school_id=user.school_id,
    )
    return {"message": "Password changed successfully."}


@router.post("/request-email-change")
def request_email_change(
    payload: EmailChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == current_user.id).first()
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    new_email = payload.new_email.strip().lower()
    if not EMAIL_RE.match(new_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid email address.",
        )
    if new_email == user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New email address must be different from your current email.",
        )

    taken = db.query(User).filter(func.lower(User.email) == new_email).first()
    if taken is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email address is already registered to another account.",
        )

    token = secrets.token_urlsafe(24)
    user.pending_email = new_email
    user.email_verify_token = token
    user.email_verify_expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
    db.commit()

    response = {
        "message": (
            f"Verification token generated for '{new_email}'. "
            "Confirm using the verification step to finalize the email change."
        ),
        "pending_email": new_email,
    }
    # In local/dev mode without SMTP configured, echo the token so verification can be tested.
    if os.getenv("EMAIL_VERIFY_DEV_ECHO", "true").lower() == "true":
        response["verification_token_dev"] = token
    return response


@router.post("/verify-email-change", response_model=UserOut)
def verify_email_change(
    payload: EmailVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = (
        db.query(User)
        .options(joinedload(User.school))
        .filter(User.id == current_user.id)
        .first()
    )
    if not user.pending_email or not user.email_verify_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No pending email change request found.",
        )

    if not secrets.compare_digest(payload.token.strip(), user.email_verify_token):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email verification token.",
        )

    exp = user.email_verify_expires_at
    if exp is not None:
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification token has expired. Please request a new email change.",
            )

    old_email = user.email
    user.email = user.pending_email
    user.pending_email = None
    user.email_verify_token = None
    user.email_verify_expires_at = None
    db.commit()
    db.refresh(user)

    record_activity(
        db,
        actor=user,
        action="EMAIL_UPDATED",
        details=f"Verified and updated email from '{old_email}' to '{user.email}'.",
        school_id=user.school_id,
    )
    return serialize_user(user)
