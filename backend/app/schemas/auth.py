"""Authentication and user profile schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    target_role: str
    experience_level: str
    headline: str
    bio: str
    preferred_theme: str
    skills: list[str]
    goals: str
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    target_role: str | None = Field(default=None, max_length=255)
    experience_level: str | None = Field(default=None, max_length=100)
    headline: str | None = Field(default=None, max_length=255)
    bio: str | None = Field(default=None, max_length=4000)
    preferred_theme: Literal["light", "dark", "system"] | None = None
    skills: list[str] | None = None
    goals: str | None = Field(default=None, max_length=4000)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime
    profile: UserProfileResponse | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

