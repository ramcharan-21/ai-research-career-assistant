"""Career roadmap and learning milestone routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.api.deps import get_current_user
from backend.app.core.exceptions import NotFoundError
from backend.app.core.rate_limit import limit_ai_requests
from backend.app.db.models import CareerRoadmap, LearningMilestone, User
from backend.app.db.session import get_db
from backend.app.schemas.roadmap import (
    MilestoneCreateRequest,
    MilestoneResponse,
    MilestoneUpdateRequest,
    RoadmapCreateRequest,
    RoadmapGenerateRequest,
    RoadmapResponse,
)
from backend.app.services.roadmap_service import (
    create_roadmap_record,
    generate_roadmap_for_user,
    toggle_milestone_status,
)

router = APIRouter(prefix="/roadmaps", tags=["Career Roadmap"])


@router.get("", response_model=list[RoadmapResponse])
def list_roadmaps(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CareerRoadmap]:
    """List career roadmaps and milestones belonging to the current user."""
    return list(
        db.scalars(
            select(CareerRoadmap)
            .options(selectinload(CareerRoadmap.milestones))
            .where(CareerRoadmap.user_id == current_user.id)
            .order_by(CareerRoadmap.updated_at.desc())
        ).all()
    )


@router.post("", response_model=RoadmapResponse, status_code=status.HTTP_201_CREATED)
def create_roadmap(
    payload: RoadmapCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CareerRoadmap:
    """Create a custom career roadmap and milestones."""
    return create_roadmap_record(
        db=db,
        user=current_user,
        title=payload.title,
        target_role=payload.target_role,
        experience_level=payload.experience_level,
        summary=payload.summary,
        recommended_skills=payload.recommended_skills,
        milestones_data=[m.model_dump() for m in payload.milestones],
    )


@router.post("/generate", response_model=RoadmapResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(limit_ai_requests)])
async def generate_roadmap(
    payload: RoadmapGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CareerRoadmap:
    """Generate a personalized career roadmap using the ADK Career Planning Specialist."""
    return await generate_roadmap_for_user(
        db=db,
        user=current_user,
        target_role=payload.target_role,
        experience_level=payload.experience_level,
        current_skills=payload.current_skills,
        focus_areas=payload.focus_areas,
    )


@router.delete("/{roadmap_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_roadmap(
    roadmap_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a user-owned career roadmap."""
    roadmap = db.scalar(
        select(CareerRoadmap).where(
            CareerRoadmap.id == roadmap_id,
            CareerRoadmap.user_id == current_user.id,
        )
    )
    if not roadmap:
        raise NotFoundError("Career roadmap not found.")
    db.delete(roadmap)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{roadmap_id}/milestones",
    response_model=MilestoneResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_milestone(
    roadmap_id: str,
    payload: MilestoneCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LearningMilestone:
    """Add a learning milestone to a user-owned roadmap."""
    roadmap = db.scalar(
        select(CareerRoadmap)
        .options(selectinload(CareerRoadmap.milestones))
        .where(
            CareerRoadmap.id == roadmap_id,
            CareerRoadmap.user_id == current_user.id,
        )
    )
    if not roadmap:
        raise NotFoundError("Career roadmap not found.")

    next_index = len(roadmap.milestones)
    milestone = LearningMilestone(
        roadmap_id=roadmap.id,
        user_id=current_user.id,
        order_index=next_index,
        title=payload.title.strip(),
        description=payload.description.strip(),
        skills=[s.strip() for s in payload.skills if s.strip()],
        estimated_hours=payload.estimated_hours,
    )
    db.add(milestone)
    db.commit()
    db.refresh(milestone)
    return milestone


@router.patch("/milestones/{milestone_id}", response_model=MilestoneResponse)
def update_milestone(
    milestone_id: str,
    payload: MilestoneUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LearningMilestone:
    """Update a learning milestone or toggle its completion status."""
    return toggle_milestone_status(
        db=db,
        user=current_user,
        milestone_id=milestone_id,
        title=payload.title,
        description=payload.description,
        skills=payload.skills,
        estimated_hours=payload.estimated_hours,
        is_completed=payload.is_completed,
    )

