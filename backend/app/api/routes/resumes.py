"""Resume upload and job-matching report routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.db.models import Resume, ResumeAnalysisReport, User
from backend.app.db.session import get_db
from backend.app.schemas.resume import (
    ResumeAnalysisReportResponse,
    ResumeAnalyzeRequest,
    ResumeResponse,
)
from backend.app.services.resume_service import (
    analyze_user_resume,
    delete_user_resume,
    upload_resume_for_user,
)

router = APIRouter(prefix="/resumes", tags=["Resume Intelligence"])


@router.get("", response_model=list[ResumeResponse])
def list_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Resume]:
    """List resumes uploaded by the authenticated user."""
    return list(
        db.scalars(
            select(Resume)
            .where(Resume.user_id == current_user.id)
            .order_by(Resume.created_at.desc())
        ).all()
    )


@router.post("/upload", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Resume:
    """Upload and parse a PDF or DOCX resume."""
    return await upload_resume_for_user(db=db, user=current_user, upload=file)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a user-owned resume and its saved reports."""
    delete_user_resume(db=db, user=current_user, resume_id=resume_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/analyze", response_model=ResumeAnalysisReportResponse, status_code=status.HTTP_201_CREATED)
def analyze_resume(
    payload: ResumeAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeAnalysisReport:
    """Analyze a saved resume against a target job description."""
    return analyze_user_resume(
        db=db,
        user=current_user,
        resume_id=payload.resume_id,
        job_title=payload.job_title,
        job_description=payload.job_description,
    )


@router.get("/reports", response_model=list[ResumeAnalysisReportResponse])
def list_resume_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ResumeAnalysisReport]:
    """List saved resume analysis reports for the authenticated user."""
    return list(
        db.scalars(
            select(ResumeAnalysisReport)
            .where(ResumeAnalysisReport.user_id == current_user.id)
            .order_by(ResumeAnalysisReport.created_at.desc())
        ).all()
    )

