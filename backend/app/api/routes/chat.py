"""AI Assistant conversation and SSE streaming routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.api.deps import get_current_user
from backend.app.core.exceptions import NotFoundError
from backend.app.core.rate_limit import limit_ai_requests
from backend.app.db.models import Conversation, User
from backend.app.db.session import get_db
from backend.app.schemas.chat import (
    ChatMessageRequest,
    ConversationCreate,
    ConversationDetailResponse,
    ConversationResponse,
)
from backend.app.services.agent_service import agent_service

router = APIRouter(prefix="/conversations", tags=["AI Assistant"])


@router.get("", response_model=list[ConversationResponse])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Conversation]:
    """List persistent conversations belonging to the current user."""
    return list(
        db.scalars(
            select(Conversation)
            .where(Conversation.user_id == current_user.id)
            .order_by(Conversation.updated_at.desc())
        ).all()
    )


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Conversation:
    """Create a new persistent conversation session."""
    conv = Conversation(
        user_id=current_user.id,
        title=payload.title.strip(),
        agent_mode=payload.agent_mode,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Conversation:
    """Fetch a single conversation and its full message history."""
    conv = db.scalar(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    if not conv:
        raise NotFoundError("Conversation not found.")
    return conv


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a user-owned conversation."""
    conv = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    if not conv:
        raise NotFoundError("Conversation not found.")
    db.delete(conv)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{conversation_id}/messages/stream", dependencies=[Depends(limit_ai_requests)])
async def stream_chat_message(
    conversation_id: str,
    payload: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Send a user message and stream the ADK agent response via Server-Sent Events."""
    conv = db.scalar(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    if not conv:
        raise NotFoundError("Conversation not found.")

    return StreamingResponse(
        agent_service.stream_conversation_turn(
            db=db,
            conversation=conv,
            user_id=current_user.id,
            user_message=payload.message.strip(),
            override_agent_mode=payload.agent_mode,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

