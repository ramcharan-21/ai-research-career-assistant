"""Conversation and AI chat schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AgentMode = Literal[
    "root_agent",
    "career_planning_agent",
    "interview_question_agent",
    "answer_evaluation_agent",
    "resume_intelligence_agent",
    "knowledge_retrieval_agent",
]


class ConversationCreate(BaseModel):
    title: str = Field(default="New Conversation", min_length=1, max_length=255)
    agent_mode: AgentMode = "root_agent"


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    role: str
    agent_name: str
    content: str
    citations: list[dict]
    created_at: datetime


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    agent_mode: str
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = []


class ChatMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    agent_mode: AgentMode | None = None

