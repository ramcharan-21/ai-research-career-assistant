"""User profile and preferences routes."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.db.models import User, UserProfile
from backend.app.db.session import get_db
from backend.app.schemas.auth import UserProfileUpdate, UserResponse

router = APIRouter(prefix="/profile", tags=["Profile"])


@router.get("", response_model=UserResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Return the authenticated user's profile and settings."""
    if not current_user.profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.put("", response_model=UserResponse)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update the authenticated user's profile, career targets, and UI theme."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    profile = current_user.profile
    if profile is None:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        db.flush()

    if payload.target_role is not None:
        profile.target_role = payload.target_role.strip()
    if payload.experience_level is not None:
        profile.experience_level = payload.experience_level.strip()
    if payload.headline is not None:
        profile.headline = payload.headline.strip()
    if payload.bio is not None:
        profile.bio = payload.bio.strip()
    if payload.preferred_theme is not None:
        profile.preferred_theme = payload.preferred_theme
    if payload.skills is not None:
        profile.skills = [s.strip() for s in payload.skills if s.strip()]
    if payload.goals is not None:
        profile.goals = payload.goals.strip()

    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)

