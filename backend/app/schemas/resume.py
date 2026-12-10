"""Resume intelligence schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    file_type: str
    file_size_bytes: int
    character_count: int
    extracted_skills: list[str]
    candidate_profile: dict
    created_at: datetime


class ResumeAnalyzeRequest(BaseModel):
    resume_id: str
    job_title: str = Field(default="Target Role", min_length=1, max_length=255)
    job_description: str = Field(min_length=10, max_length=20000)


class ResumeAnalysisReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    resume_id: str
    job_title: str
    job_description: str
    required_skills: list[str]
    matched_skills: list[str]
    missing_skills: list[str]
    match_percentage: float
    relevant_projects: list[dict]
    recommendations: list[str]
    score_note: str
    created_at: datetime

