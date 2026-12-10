"""Interview preparation and answer evaluation schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class InterviewCreateRequest(BaseModel):
    target_role: str = Field(min_length=2, max_length=255)
    interview_type: Literal["technical", "hr", "mixed"] = "technical"
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    topic: str = Field(default="", max_length=255)
    question_count: int = Field(default=5, ge=1, le=10)


class InterviewAnswerSubmitRequest(BaseModel):
    question_index: int = Field(ge=0)
    answer_text: str = Field(min_length=5, max_length=12000)


class InterviewAnswerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    question_index: int
    question_text: str
    answer_text: str
    evaluation_feedback: str
    strengths: list[str]
    missing_points: list[str]
    improvements: list[str]
    suggested_answer: str
    score: int | None
    created_at: datetime


class InterviewSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    target_role: str
    interview_type: str
    difficulty: str
    topic: str
    questions: list[dict]
    answers: list[InterviewAnswerResponse] = []
    created_at: datetime

