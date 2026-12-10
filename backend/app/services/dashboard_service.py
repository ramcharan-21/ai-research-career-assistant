"""Database-derived dashboard statistics and activity aggregation."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db.models import (
    CareerRoadmap,
    Conversation,
    InterviewAnswer,
    InterviewSession,
    KnowledgeDocument,
    LearningMilestone,
    Message,
    Resume,
    ResumeAnalysisReport,
    User,
)
from backend.app.services.rag_service import list_shared_sample_documents


def get_dashboard_summary(db: Session, user: User) -> dict:
    """Compute real PostgreSQL-derived dashboard metrics for the current user."""
    total_conversations = (
        db.scalar(
            select(func.count(Conversation.id)).where(Conversation.user_id == user.id)
        )
        or 0
    )
    total_messages = (
        db.scalar(
            select(func.count(Message.id))
            .join(Conversation, Message.conversation_id == Conversation.id)
            .where(Conversation.user_id == user.id)
        )
        or 0
    )
    total_resumes = (
        db.scalar(select(func.count(Resume.id)).where(Resume.user_id == user.id)) or 0
    )
    total_resume_reports = (
        db.scalar(
            select(func.count(ResumeAnalysisReport.id)).where(
                ResumeAnalysisReport.user_id == user.id
            )
        )
        or 0
    )
    avg_match = db.scalar(
        select(func.avg(ResumeAnalysisReport.match_percentage)).where(
            ResumeAnalysisReport.user_id == user.id
        )
    )
    latest_report = db.scalar(
        select(ResumeAnalysisReport)
        .where(ResumeAnalysisReport.user_id == user.id)
        .order_by(ResumeAnalysisReport.created_at.desc())
        .limit(1)
    )

    total_interview_sessions = (
        db.scalar(
            select(func.count(InterviewSession.id)).where(
                InterviewSession.user_id == user.id
            )
        )
        or 0
    )
    total_interview_answers = (
        db.scalar(
            select(func.count(InterviewAnswer.id)).where(
                InterviewAnswer.user_id == user.id
            )
        )
        or 0
    )
    avg_interview_score = db.scalar(
        select(func.avg(InterviewAnswer.score)).where(
            InterviewAnswer.user_id == user.id,
            InterviewAnswer.score.is_not(None),
        )
    )

    private_knowledge_documents = (
        db.scalar(
            select(func.count(KnowledgeDocument.id)).where(
                KnowledgeDocument.user_id == user.id
            )
        )
        or 0
    )
    private_knowledge_chunks = (
        db.scalar(
            select(func.coalesce(func.sum(KnowledgeDocument.chunk_count), 0)).where(
                KnowledgeDocument.user_id == user.id
            )
        )
        or 0
    )

    shared_info = list_shared_sample_documents()
    shared_docs = int(shared_info.get("total_documents", 0)) if shared_info.get("success") else 0
    shared_chunks = (
        int(shared_info.get("total_chunks_in_store", 0)) if shared_info.get("success") else 0
    )

    total_roadmaps = (
        db.scalar(
            select(func.count(CareerRoadmap.id)).where(CareerRoadmap.user_id == user.id)
        )
        or 0
    )
    total_milestones = (
        db.scalar(
            select(func.count(LearningMilestone.id)).where(
                LearningMilestone.user_id == user.id
            )
        )
        or 0
    )
    completed_milestones = (
        db.scalar(
            select(func.count(LearningMilestone.id)).where(
                LearningMilestone.user_id == user.id,
                LearningMilestone.is_completed.is_(True),
            )
        )
        or 0
    )
    roadmap_completion_percentage = (
        round((completed_milestones / total_milestones) * 100.0, 1)
        if total_milestones > 0
        else 0.0
    )

    recent_reports_rows = list(
        db.scalars(
            select(ResumeAnalysisReport)
            .where(ResumeAnalysisReport.user_id == user.id)
            .order_by(ResumeAnalysisReport.created_at.desc())
            .limit(5)
        ).all()
    )
    recent_reports = [
        {
            "id": r.id,
            "job_title": r.job_title,
            "match_percentage": r.match_percentage,
            "matched_count": len(r.matched_skills),
            "missing_count": len(r.missing_skills),
            "created_at": r.created_at.isoformat(),
        }
        for r in recent_reports_rows
    ]

    recent_interviews_rows = list(
        db.scalars(
            select(InterviewSession)
            .where(InterviewSession.user_id == user.id)
            .order_by(InterviewSession.created_at.desc())
            .limit(5)
        ).all()
    )
    recent_interviews = [
        {
            "id": s.id,
            "target_role": s.target_role,
            "interview_type": s.interview_type,
            "difficulty": s.difficulty,
            "question_count": len(s.questions),
            "answer_count": len(s.answers),
            "created_at": s.created_at.isoformat(),
        }
        for s in recent_interviews_rows
    ]

    activity: list[dict] = []
    for conv in db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(4)
    ):
        activity.append({
            "id": conv.id,
            "category": "chat",
            "title": conv.title,
            "detail": f"Agent: {conv.agent_mode}",
            "timestamp": conv.updated_at,
        })
    for r in recent_reports_rows[:4]:
        activity.append({
            "id": r.id,
            "category": "resume",
            "title": f"Resume analysis: {r.job_title}",
            "detail": f"{r.match_percentage}% keyword coverage",
            "timestamp": r.created_at,
        })
    for s in recent_interviews_rows[:4]:
        activity.append({
            "id": s.id,
            "category": "interview",
            "title": f"Interview prep: {s.target_role}",
            "detail": f"{s.interview_type} · {s.difficulty}",
            "timestamp": s.created_at,
        })
    for kd in db.scalars(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.user_id == user.id)
        .order_by(KnowledgeDocument.created_at.desc())
        .limit(4)
    ):
        activity.append({
            "id": kd.id,
            "category": "knowledge",
            "title": f"Indexed {kd.filename}",
            "detail": f"{kd.chunk_count} chunks",
            "timestamp": kd.created_at,
        })

    activity.sort(key=lambda item: item["timestamp"], reverse=True)

    return {
        "total_conversations": total_conversations,
        "total_messages": total_messages,
        "total_resumes": total_resumes,
        "total_resume_reports": total_resume_reports,
        "average_keyword_match": round(float(avg_match), 1) if avg_match is not None else None,
        "latest_keyword_match": (
            round(float(latest_report.match_percentage), 1) if latest_report else None
        ),
        "total_interview_sessions": total_interview_sessions,
        "total_interview_answers": total_interview_answers,
        "average_interview_score": (
            round(float(avg_interview_score), 1) if avg_interview_score is not None else None
        ),
        "private_knowledge_documents": private_knowledge_documents,
        "private_knowledge_chunks": int(private_knowledge_chunks),
        "shared_knowledge_documents": shared_docs,
        "shared_knowledge_chunks": shared_chunks,
        "total_roadmaps": total_roadmaps,
        "total_milestones": total_milestones,
        "completed_milestones": completed_milestones,
        "roadmap_completion_percentage": roadmap_completion_percentage,
        "recent_activity": activity[:10],
        "recent_reports": recent_reports,
        "recent_interviews": recent_interviews,
    }

