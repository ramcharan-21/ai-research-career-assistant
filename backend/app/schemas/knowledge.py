"""Knowledge hub and RAG schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    file_type: str
    file_size_bytes: int
    content_hash: str
    chunk_count: int
    chunk_size: int
    chunk_overlap: int
    collection_name: str
    indexed_at: datetime
    created_at: datetime


class KnowledgeUploadResponse(BaseModel):
    status: str
    message: str
    document: KnowledgeDocumentResponse


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=4, ge=1, le=12)
    scope: Literal["private", "shared", "all"] = "all"


class KnowledgeSearchHit(BaseModel):
    source: str
    relative_source: str
    file_type: str
    chunk_index: int
    total_chunks: int
    similarity_score: float
    citation: str
    excerpt: str
    scope: Literal["private", "shared"]


class KnowledgeSearchResponse(BaseModel):
    query: str
    scope: str
    empty_knowledge_base: bool
    content_trust_policy: str
    results: list[KnowledgeSearchHit]


class KnowledgeAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    top_k: int = Field(default=4, ge=1, le=10)
    scope: Literal["private", "shared", "all"] = "all"


class KnowledgeAskResponse(BaseModel):
    question: str
    answer: str
    citations: list[KnowledgeSearchHit]
    content_trust_policy: str

