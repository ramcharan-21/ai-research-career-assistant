"""Interview preparation and answer evaluation routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.api.deps import get_current_user
from backend.app.core.exceptions import NotFoundError
from backend.app.core.rate_limit import limit_ai_requests
from backend.app.db.models import InterviewAnswer, InterviewSession, User
from backend.app.db.session import get_db
from backend.app.schemas.interview import (
    InterviewAnswerResponse,
    InterviewAnswerSubmitRequest,
    InterviewCreateRequest,
    InterviewSessionResponse,
)
from backend.app.services.interview_service import (
    create_interview_session,
    submit_interview_answer,
)

router = APIRouter(prefix="/interviews", tags=["Interview Preparation"])


@router.get("", response_model=list[InterviewSessionResponse])
def list_interview_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InterviewSession]:
    """List interview preparation sessions and saved evaluations for the user."""
    return list(
        db.scalars(
            select(InterviewSession)
            .options(selectinload(InterviewSession.answers))
            .where(InterviewSession.user_id == current_user.id)
            .order_by(InterviewSession.created_at.desc())
        ).all()
    )


@router.post("", response_model=InterviewSessionResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(limit_ai_requests)])
async def create_interview(
    payload: InterviewCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewSession:
    """Generate role-based technical or HR interview questions."""
    return await create_interview_session(
        db=db,
        user=current_user,
        target_role=payload.target_role,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        topic=payload.topic,
        question_count=payload.question_count,
    )


@router.get("/{session_id}", response_model=InterviewSessionResponse)
def get_interview_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewSession:
    """Fetch a single user-owned interview session."""
    session = db.scalar(
        select(InterviewSession)
        .options(selectinload(InterviewSession.answers))
        .where(
            InterviewSession.id == session_id,
            InterviewSession.user_id == current_user.id,
        )
    )
    if not session:
        raise NotFoundError("Interview session not found.")
    return session


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interview_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a user-owned interview session."""
    session = db.scalar(
        select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.user_id == current_user.id,
        )
    )
    if not session:
        raise NotFoundError("Interview session not found.")
    db.delete(session)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{session_id}/answers",
    response_model=InterviewAnswerResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_ai_requests)],
)
async def evaluate_answer(
    session_id: str,
    payload: InterviewAnswerSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewAnswer:
    """Submit an interview answer for AI evaluation and constructive feedback."""
    return await submit_interview_answer(
        db=db,
        user=current_user,
        session_id=session_id,
        question_index=payload.question_index,
        answer_text=payload.answer_text,
    )

