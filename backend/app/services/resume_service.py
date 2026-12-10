"""Resume upload, profile extraction, and job-matching report service."""

from __future__ import annotations

from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from career_assistant.career_report import generate_career_report
from career_assistant.resume_profile import extract_resume_profile
from backend.app.core.config import get_settings
from backend.app.core.exceptions import (
    AppError,
    NotFoundError,
    PayloadTooLargeError,
)
from backend.app.core.security import resolve_safe_user_path, sanitize_filename
from backend.app.db.models import Resume, ResumeAnalysisReport, User

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx"}


async def upload_resume_for_user(
    db: Session,
    user: User,
    upload: UploadFile,
) -> Resume:
    """Validate, safely store, parse, and persist a user resume."""
    settings = get_settings()
    safe_name = sanitize_filename(upload.filename or "")
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_RESUME_EXTENSIONS:
        raise AppError(
            f"Unsupported resume file type '{ext}'. Only PDF and DOCX are supported.",
            status_code=400,
            code="unsupported_file_type",
        )

    content = await upload.read()
    if not content:
        raise AppError("Uploaded resume file is empty.", status_code=400, code="empty_file")
    if len(content) > settings.max_upload_size_bytes:
        raise PayloadTooLargeError(
            f"Resume exceeds maximum size of {settings.max_upload_size_bytes // (1024 * 1024)} MB."
        )

    dest_path = resolve_safe_user_path(settings.resumes_storage_dir, user.id, safe_name)
    dest_path.write_bytes(content)

    profile = extract_resume_profile(str(dest_path))
    if not profile.get("success"):
        dest_path.unlink(missing_ok=True)
        raise AppError(
            profile.get("error", "Could not parse uploaded resume."),
            status_code=400,
            code="resume_parse_error",
        )

    resume = Resume(
        user_id=user.id,
        filename=safe_name,
        stored_path=str(dest_path),
        file_type=ext,
        file_size_bytes=len(content),
        character_count=profile.get("character_count", 0),
        extracted_skills=profile.get("extracted_skills", []),
        candidate_profile={
            "contact": profile.get("contact", {}),
            "education": profile.get("education", ""),
            "experience": profile.get("experience", ""),
            "projects": profile.get("projects", ""),
            "skills": profile.get("skills", ""),
            "certifications": profile.get("certifications", ""),
            "achievements": profile.get("achievements", ""),
            "coding_profiles": profile.get("coding_profiles", ""),
        },
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


def analyze_user_resume(
    db: Session,
    user: User,
    resume_id: str,
    job_title: str,
    job_description: str,
) -> ResumeAnalysisReport:
    """Run Phase 1-4 career report generation on a user-owned resume."""
    resume = db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
    )
    if not resume:
        raise NotFoundError("Resume not found.")

    report_data = generate_career_report(
        resume_path=resume.stored_path,
        job_description=job_description,
    )
    if not report_data.get("success"):
        raise AppError(
            report_data.get("error", "Resume analysis failed."),
            status_code=400,
            code="resume_analysis_error",
        )

    job_match = report_data["job_match"]
    report = ResumeAnalysisReport(
        user_id=user.id,
        resume_id=resume.id,
        job_title=job_title.strip() or "Target Role",
        job_description=job_description.strip(),
        required_skills=job_match.get("required_skills", []),
        matched_skills=job_match.get("matched_skills", []),
        missing_skills=job_match.get("missing_skills", []),
        match_percentage=float(job_match.get("match_percentage", 0.0)),
        relevant_projects=report_data.get("relevant_projects", []),
        recommendations=report_data.get("recommendations", []),
        score_note=report_data.get(
            "score_note",
            "This is a recognized keyword coverage score, not a hiring probability or complete ATS score.",
        ),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def delete_user_resume(db: Session, user: User, resume_id: str) -> None:
    """Delete a user-owned resume and its stored file."""
    resume = db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
    )
    if not resume:
        raise NotFoundError("Resume not found.")
    Path(resume.stored_path).unlink(missing_ok=True)
    db.delete(resume)
    db.commit()

