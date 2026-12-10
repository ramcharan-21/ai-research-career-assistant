"""Authentication routes: registration, login, and current user."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.api.deps import get_current_user
from backend.app.core.config import get_settings
from backend.app.core.exceptions import AuthenticationError, ConflictError, RateLimitError
from backend.app.core.rate_limit import limit_auth_requests, limit_register_requests
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.db.models import User, UserProfile
from backend.app.db.session import get_db
from backend.app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_register_requests)],
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new user account with bcrypt password hashing and JWT issuance."""
    settings = get_settings()
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise ConflictError("An account with this email already exists.")

    if settings.max_registered_users > 0:
        user_count = db.scalar(select(func.count()).select_from(User)) or 0
        if user_count >= settings.max_registered_users:
            raise RateLimitError(
                "Public registration capacity limit reached. Please contact the administrator.",
                retry_after_seconds=3600,
            )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(user_id=user.id)
    db.add(profile)
    db.commit()

    created = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == user.id)
    )
    assert created is not None
    token = create_access_token(created.id)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(created))


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(limit_auth_requests)],
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an existing user and issue a signed JWT."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.email == normalized_email)
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise AuthenticationError("Invalid email or password.")
    if not user.is_active:
        raise AuthenticationError("User account is inactive.")

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated user's account and profile."""
    return UserResponse.model_validate(current_user)

