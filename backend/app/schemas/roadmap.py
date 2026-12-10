"""Career roadmap and learning milestone schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MilestoneCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(default="", max_length=2000)
    skills: list[str] = Field(default_factory=list)
    estimated_hours: int = Field(default=10, ge=1, le=500)


class MilestoneUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    skills: list[str] | None = None
    estimated_hours: int | None = Field(default=None, ge=1, le=500)
    is_completed: bool | None = None


class MilestoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    roadmap_id: str
    order_index: int
    title: str
    description: str
    skills: list[str]
    estimated_hours: int
    is_completed: bool
    completed_at: datetime | None
    created_at: datetime


class RoadmapCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    target_role: str = Field(min_length=2, max_length=255)
    experience_level: str = Field(default="intermediate", max_length=100)
    summary: str = Field(default="", max_length=4000)
    recommended_skills: list[str] = Field(default_factory=list)
    milestones: list[MilestoneCreateRequest] = Field(default_factory=list)


class RoadmapGenerateRequest(BaseModel):
    target_role: str = Field(min_length=2, max_length=255)
    experience_level: str = Field(default="intermediate", max_length=100)
    current_skills: list[str] = Field(default_factory=list)
    focus_areas: str = Field(default="", max_length=1000)


class RoadmapResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    target_role: str
    experience_level: str
    summary: str
    recommended_skills: list[str]
    milestones: list[MilestoneResponse] = []
    created_at: datetime
    updated_at: datetime

