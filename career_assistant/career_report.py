"""Generalized resume-to-job career report generation."""

from __future__ import annotations

import re

from career_assistant.job_matcher import detect_skills, match_job_description
from career_assistant.resume_profile import extract_resume_profile

_BULLET_PREFIX_RE = re.compile(r"^\s*(?:[\u2022\u25aa\u25cf*\-]|\u2013)\s+")
_NUMBERED_HEADING_RE = re.compile(r"^\s*\d+[.)]\s+(.+)$")


def normalize_text(text: str) -> str:
    """Normalize common PDF extraction spacing artifacts without altering casing clues."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"(?i)\b(scikit)\s*-\s*(learn)\b", r"\1-\2", text)
    text = re.sub(r"(?i)\b(fast)\s*(api)\b", r"\1\2", text)
    text = re.sub(r"(?i)\b(tensor)\s*(flow)\b", r"\1\2", text)
    text = re.sub(r"(?i)\b(xg)\s*(boost)\b", r"\1\2", text)
    text = re.sub(r"(?i)\b(chroma)\s*(db)\b", r"\1\2", text)
    return text


def _is_project_heading(line: str, has_current_description: bool) -> bool:
    """Heuristically identify candidate project heading lines without hardcoding names."""
    stripped = line.strip()
    if not stripped or _BULLET_PREFIX_RE.match(line):
        return False

    if stripped.startswith("#") or _NUMBERED_HEADING_RE.match(stripped):
        return True

    # Title lines often stay concise (<= 10 words), contain a pipe/date/stack separator,
    # or do not end in a period when starting a new block.
    if "|" in stripped or re.search(r"\((?:19|20)\d{2}|present", stripped, re.IGNORECASE):
        return True

    words = stripped.split()
    if len(words) <= 8 and not stripped.endswith((".", ",", ";")):
        # Avoid treating a short trailing sentence fragment as a brand new title
        # if the current block already has prose without bullets unless title-cased.
        if not has_current_description or stripped[0].isupper():
            return True

    return False


def parse_project_blocks(projects_text: str) -> list[dict]:
    """Parse arbitrary project descriptions into structured (project, description) blocks."""
    if not projects_text or not projects_text.strip():
        return []

    blocks: list[dict] = []
    current_title: str | None = None
    current_desc: list[str] = []
    saw_blank_line = False

    def _flush() -> None:
        nonlocal current_title, current_desc
        if current_title or current_desc:
            blocks.append({
                "project": current_title or "Project",
                "description": " ".join(current_desc).strip(),
            })
            current_title = None
            current_desc = []

    for raw_line in projects_text.splitlines():
        line = raw_line.strip()
        if not line:
            saw_blank_line = True
            continue

        is_bullet = bool(_BULLET_PREFIX_RE.match(raw_line))
        if not is_bullet and (
            current_title is None
            or saw_blank_line
            or _is_project_heading(line, bool(current_desc))
        ):
            # If the previous title has no description yet and a blank line didn't separate
            # them, only start a new block when the new line looks clearly distinct.
            if current_title is not None and (current_desc or saw_blank_line):
                _flush()
            if current_title is None:
                cleaned_title = re.sub(r"^#+\s*", "", line)
                num_match = _NUMBERED_HEADING_RE.match(cleaned_title)
                if num_match:
                    cleaned_title = num_match.group(1)
                current_title = cleaned_title.strip()
                saw_blank_line = False
                continue

        saw_blank_line = False
        cleaned_desc = _BULLET_PREFIX_RE.sub("", raw_line).strip()
        if cleaned_desc:
            current_desc.append(cleaned_desc)

    _flush()
    return blocks


def analyze_project_relevance(
    projects_text: str,
    required_skills: list[str],
    preferred_skills: list[str] | None = None,
) -> list[dict]:
    """Identify candidate projects that demonstrate required or preferred job skills."""
    if not projects_text.strip() or (not required_skills and not preferred_skills):
        return []

    preferred = preferred_skills or []
    project_blocks = parse_project_blocks(projects_text)
    results: list[dict] = []

    for block in project_blocks:
        full_text = f"{block['project']}\n{block['description']}"
        detected_skills = set(detect_skills(normalize_text(full_text)))

        matched_required = [skill for skill in required_skills if skill in detected_skills]
        matched_preferred = [skill for skill in preferred if skill in detected_skills]

        if matched_required or matched_preferred:
            entry = {
                "project": block["project"],
                "relevant_skills": matched_required or matched_preferred,
                "relevance_note": (
                    "Matched required or preferred skills were detected in this project's "
                    "title or description."
                ),
            }
            if matched_preferred:
                entry["matching_preferred_skills"] = matched_preferred
            results.append(entry)

    return results


def generate_career_report(
    resume_path: str,
    job_description: str,
) -> dict:
    """Generate a combined resume and job-matching report."""
    profile = extract_resume_profile(resume_path)
    if not profile.get("success"):
        return {
            "success": False,
            "error": profile.get("error", "Resume processing failed."),
        }

    if not job_description.strip():
        return {
            "success": False,
            "error": "Please provide a job description.",
        }

    matching = match_job_description(
        profile.get("extracted_skills", []),
        job_description,
        skill_evidence=profile.get("skill_evidence", {}),
        resume_experience_years=profile.get("extracted_experience_years"),
    )

    if matching["total_required_skills"] == 0:
        return {
            "success": False,
            "error": "No recognized technical skills were found in the job description.",
        }

    relevant_projects = analyze_project_relevance(
        profile.get("projects", ""),
        matching["required_skills"],
        preferred_skills=matching.get("preferred_skills", []),
    )

    missing_required = matching["missing_skills"]
    missing_preferred = matching.get("missing_preferred_skills", [])

    recommendations = [
        f"[Required] Learn or strengthen {skill} and document concrete project usage."
        for skill in missing_required
    ]
    recommendations.extend(
        f"[Preferred] Consider building familiarity with {skill}."
        for skill in missing_preferred
    )

    if matching.get("experience_alignment") == "below_requirement":
        recommendations.append(
            f"The role requests {matching['required_experience_years']}+ years of experience; "
            "highlight measurable engineering impact and production ownership."
        )

    if relevant_projects:
        recommendations.append(
            "Highlight the listed relevant projects and explain your actual contributions "
            "and measurable results."
        )
    else:
        recommendations.append(
            "Review project descriptions and clearly document the technologies actually used."
        )

    return {
        "success": True,
        "resume_filename": profile["filename"],
        "candidate_profile": {
            "contact": profile.get("contact", {}),
            "summary": profile.get("summary", ""),
            "education": profile.get("education", ""),
            "experience": profile.get("experience", ""),
            "internships": profile.get("internships", ""),
            "projects": profile.get("projects", ""),
            "resume_skills": profile.get("extracted_skills", []),
            "skill_categories": profile.get("skill_categories", {}),
            "skill_evidence": profile.get("skill_evidence", {}),
            "extracted_experience_years": profile.get("extracted_experience_years"),
            "certifications": profile.get("certifications", ""),
            "achievements": profile.get("achievements", ""),
            "coding_profiles": profile.get("coding_profiles", ""),
        },
        "job_match": {
            "required_skills": matching["required_skills"],
            "matched_skills": matching["matched_skills"],
            "missing_skills": missing_required,
            "preferred_skills": matching.get("preferred_skills", []),
            "matched_preferred_skills": matching.get("matched_preferred_skills", []),
            "missing_preferred_skills": missing_preferred,
            "total_required_skills": matching["total_required_skills"],
            "total_matched_skills": matching["total_matched_skills"],
            "match_percentage": matching["match_percentage"],
            "weighted_match_score": matching["weighted_match_score"],
            "scoring_formula": matching["scoring_formula"],
            "required_experience_years": matching.get("required_experience_years"),
            "candidate_experience_years": matching.get("candidate_experience_years"),
            "experience_alignment": matching.get("experience_alignment"),
            "skill_categories": matching.get("skill_categories", {}),
            "skill_evidence": matching.get("skill_evidence", {}),
        },
        "relevant_projects": relevant_projects,
        "recommendations": recommendations,
        "score_note": (
            "This keyword coverage and weighted skill match score measures recognized "
            "technical skill overlap only. It is not a complete ATS score, hiring "
            "probability, or employment guarantee."
        ),
    }
