"""Dashboard analytics schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class RecentActivityItem(BaseModel):
    id: str
    category: str
    title: str
    detail: str
    timestamp: datetime


class DashboardSummaryResponse(BaseModel):
    total_conversations: int
    total_messages: int
    total_resumes: int
    total_resume_reports: int
    average_keyword_match: float | None
    latest_keyword_match: float | None
    total_interview_sessions: int
    total_interview_answers: int
    average_interview_score: float | None
    private_knowledge_documents: int
    private_knowledge_chunks: int
    shared_knowledge_documents: int
    shared_knowledge_chunks: int
    total_roadmaps: int
    total_milestones: int
    completed_milestones: int
    roadmap_completion_percentage: float
    recent_activity: list[RecentActivityItem]
    recent_reports: list[dict]
    recent_interviews: list[dict]

