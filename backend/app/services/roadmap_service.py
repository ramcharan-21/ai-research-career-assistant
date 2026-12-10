"""Career roadmap and learning milestone service."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.exceptions import NotFoundError
from backend.app.db.models import CareerRoadmap, LearningMilestone, User
from backend.app.services.agent_service import agent_service


def _extract_json_block(text: str) -> dict | None:
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def create_roadmap_record(
    db: Session,
    user: User,
    title: str,
    target_role: str,
    experience_level: str,
    summary: str,
    recommended_skills: list[str],
    milestones_data: list[dict],
) -> CareerRoadmap:
    """Create a CareerRoadmap with ordered LearningMilestone rows."""
    roadmap = CareerRoadmap(
        user_id=user.id,
        title=title.strip(),
        target_role=target_role.strip(),
        experience_level=experience_level.strip(),
        summary=summary.strip(),
        recommended_skills=[s.strip() for s in recommended_skills if s.strip()],
    )
    db.add(roadmap)
    db.flush()

    for idx, item in enumerate(milestones_data):
        milestone = LearningMilestone(
            roadmap_id=roadmap.id,
            user_id=user.id,
            order_index=idx,
            title=str(item.get("title", f"Milestone {idx + 1}")).strip(),
            description=str(item.get("description", "")).strip(),
            skills=[str(s).strip() for s in (item.get("skills") or []) if str(s).strip()],
            estimated_hours=max(1, int(item.get("estimated_hours", 10))),
            is_completed=False,
        )
        db.add(milestone)

    db.commit()
    db.refresh(roadmap)
    return roadmap


async def generate_roadmap_for_user(
    db: Session,
    user: User,
    target_role: str,
    experience_level: str,
    current_skills: list[str],
    focus_areas: str,
) -> CareerRoadmap:
    """Generate a personalized career roadmap via the Career Planning Specialist."""
    skills_str = ", ".join(current_skills) if current_skills else "None specified"
    focus_str = focus_areas.strip() or "Core fundamentals to production readiness"
    prompt = (
        f"Create a realistic, structured learning roadmap for becoming a '{target_role}' "
        f"at '{experience_level}' level.\n"
        f"Current skills: {skills_str}\n"
        f"Focus areas: {focus_str}\n\n"
        "Return ONLY valid JSON with keys:\n"
        '- "title": string\n'
        '- "summary": concise overview string\n'
        '- "recommended_skills": list of skill strings\n'
        '- "milestones": list of 4 to 6 objects, each with keys: '
        '"title", "description", "skills" (list), "estimated_hours" (integer).'
    )
    raw_text, _, _ = await agent_service.run_prompt(
        agent_name="career_planning_agent",
        user_id=user.id,
        prompt=prompt,
    )
    parsed = _extract_json_block(raw_text)
    if parsed and isinstance(parsed.get("milestones"), list) and parsed["milestones"]:
        title = str(parsed.get("title") or f"{target_role} Roadmap")
        summary = str(parsed.get("summary") or raw_text[:600])
        rec_skills = [str(s) for s in (parsed.get("recommended_skills") or [])]
        milestones = parsed["milestones"]
    else:
        title = f"{target_role} Learning Roadmap"
        summary = raw_text.strip()
        rec_skills = current_skills
        milestones = [
            {
                "title": f"{target_role} Core Foundations",
                "description": raw_text.strip()[:800],
                "skills": current_skills[:5],
                "estimated_hours": 15,
            }
        ]

    return create_roadmap_record(
        db=db,
        user=user,
        title=title,
        target_role=target_role,
        experience_level=experience_level,
        summary=summary,
        recommended_skills=rec_skills,
        milestones_data=milestones,
    )


def toggle_milestone_status(
    db: Session,
    user: User,
    milestone_id: str,
    title: str | None = None,
    description: str | None = None,
    skills: list[str] | None = None,
    estimated_hours: int | None = None,
    is_completed: bool | None = None,
) -> LearningMilestone:
    """Update milestone fields or toggle completion status for a user."""
    milestone = db.scalar(
        select(LearningMilestone).where(
            LearningMilestone.id == milestone_id,
            LearningMilestone.user_id == user.id,
        )
    )
    if not milestone:
        raise NotFoundError("Learning milestone not found.")

    if title is not None:
        milestone.title = title.strip()
    if description is not None:
        milestone.description = description.strip()
    if skills is not None:
        milestone.skills = [s.strip() for s in skills if s.strip()]
    if estimated_hours is not None:
        milestone.estimated_hours = estimated_hours
    if is_completed is not None:
        milestone.is_completed = is_completed
        milestone.completed_at = datetime.now(timezone.utc) if is_completed else None

    roadmap = db.scalar(select(CareerRoadmap).where(CareerRoadmap.id == milestone.roadmap_id))
    if roadmap:
        roadmap.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(milestone)
    return milestone

