"""Research & Knowledge Hub routes with strict user-isolated RAG."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from career_assistant.text_chunker import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE
from backend.app.api.deps import get_current_user
from backend.app.core.rate_limit import limit_ai_requests
from backend.app.db.models import KnowledgeDocument, User
from backend.app.db.session import get_db
from backend.app.schemas.knowledge import (
    KnowledgeAskRequest,
    KnowledgeAskResponse,
    KnowledgeDocumentResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    KnowledgeUploadResponse,
)
from backend.app.services.rag_service import (
    ask_knowledge_question,
    delete_user_knowledge_document,
    list_shared_sample_documents,
    reindex_user_knowledge_base,
    search_user_and_shared_knowledge,
    upload_and_index_knowledge_document,
)

router = APIRouter(prefix="/knowledge", tags=["Research & Knowledge Hub"])


@router.get("/documents", response_model=list[KnowledgeDocumentResponse])
def list_private_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[KnowledgeDocument]:
    """List private knowledge documents belonging strictly to the authenticated user."""
    return list(
        db.scalars(
            select(KnowledgeDocument)
            .where(KnowledgeDocument.user_id == current_user.id)
            .order_by(KnowledgeDocument.created_at.desc())
        ).all()
    )


@router.get("/shared")
def list_shared_documents(
    _current_user: User = Depends(get_current_user),
) -> dict:
    """List read-only shared sample knowledge base documents."""
    return list_shared_sample_documents()


@router.post("/documents/upload", response_model=KnowledgeUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    chunk_size: int = Form(DEFAULT_CHUNK_SIZE),
    chunk_overlap: int = Form(DEFAULT_CHUNK_OVERLAP),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KnowledgeUploadResponse:
    """Upload, deduplicate, and index a PDF, DOCX, TXT, or Markdown document for the user."""
    upload_status, message, document = await upload_and_index_knowledge_document(
        db=db,
        user=current_user,
        upload=file,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    return KnowledgeUploadResponse(
        status=upload_status,
        message=message,
        document=KnowledgeDocumentResponse.model_validate(document),
    )


@router.post("/reindex")
def reindex_private_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Re-verify and index private documents in the user's isolated vector store."""
    return reindex_user_knowledge_base(db=db, user=current_user)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_private_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a user's private document from DB, ChromaDB, and disk."""
    delete_user_knowledge_document(db=db, user=current_user, document_id=document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/search", response_model=KnowledgeSearchResponse)
def search_knowledge(
    payload: KnowledgeSearchRequest,
    current_user: User = Depends(get_current_user),
) -> dict:
    """Perform semantic search across the user's private KB and/or shared sample KB."""
    return search_user_and_shared_knowledge(
        user=current_user,
        query=payload.query,
        top_k=payload.top_k,
        scope=payload.scope,
    )


@router.post("/ask", response_model=KnowledgeAskResponse, dependencies=[Depends(limit_ai_requests)])
async def ask_knowledge(
    payload: KnowledgeAskRequest,
    current_user: User = Depends(get_current_user),
) -> dict:
    """Ask a question grounded in retrieved documents with explicit source citations."""
    return await ask_knowledge_question(
        user=current_user,
        question=payload.question,
        top_k=payload.top_k,
        scope=payload.scope,
    )

