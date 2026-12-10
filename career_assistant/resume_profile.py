"""Generalized resume section parsing, contact extraction, and skill evidence."""

from __future__ import annotations

import re
from datetime import datetime

from career_assistant.job_matcher import (
    SKILL_ALIASES,
    categorize_skills,
    detect_skills,
)
from career_assistant.resume_parser import extract_resume_text

SECTION_ALIASES: dict[str, list[str]] = {
    "summary": [
        "summary",
        "professional summary",
        "career summary",
        "profile",
        "objective",
        "career objective",
        "about me",
        "overview",
    ],
    "education": [
        "education",
        "academic background",
        "educational qualifications",
        "academic qualifications",
        "academics",
    ],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
        "career history",
    ],
    "internships": [
        "internship",
        "internships",
        "industrial training",
    ],
    "projects": [
        "projects",
        "personal projects",
        "academic projects",
        "key projects",
        "notable projects",
        "selected projects",
    ],
    "skills": [
        "skills",
        "technical skills",
        "skills summary",
        "core competencies",
        "core skills",
        "technologies",
        "tech stack",
        "tools and technologies",
    ],
    "certifications": [
        "certifications",
        "certificates",
        "licenses and certifications",
        "courses and certifications",
        "courses & certifications",
    ],
    "achievements": [
        "achievements",
        "awards and achievements",
        "awards",
        "honors",
        "honors and awards",
        "publications",
    ],
    "coding_profiles": [
        "coding profiles",
        "coding platforms",
        "competitive programming",
        "developer profiles",
        "online profiles",
        "links",
    ],
}

_GENERIC_HEADER_TERMS = {
    "resume",
    "curriculum vitae",
    "cv",
    "profile",
    "confidential",
}


def extract_contact_info(text: str) -> dict:
    """Extract contact details, candidate name, and professional links."""
    email_match = re.search(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        text,
    )
    phone_match = re.search(
        r"(?<!\d)(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}(?!\d)",
        text,
    )
    linkedin_match = re.search(
        r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?",
        text,
        re.IGNORECASE,
    )
    github_match = re.search(
        r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+/?",
        text,
        re.IGNORECASE,
    )
    urls = re.findall(r"https?://[^\s,;)>]+", text)

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    name_candidate = ""
    for line in lines[:5]:
        lowered = line.lower().strip(":#- ")
        if lowered in _GENERIC_HEADER_TERMS:
            continue
        if "@" in line or "http" in lowered or re.search(r"\d{5,}", line):
            continue
        if len(line.split()) <= 6:
            name_candidate = line.split("|")[0].strip()
            break

    return {
        "name_candidate": name_candidate,
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0).strip() if phone_match else "",
        "linkedin": linkedin_match.group(0) if linkedin_match else "",
        "github": github_match.group(0) if github_match else "",
        "links": list(dict.fromkeys(urls)),
    }


def _match_section_heading(line: str, alias_map: dict[str, str]) -> tuple[str | None, str]:
    """Identify a section heading with optional prefixes/suffixes or inline body."""
    cleaned = re.sub(r"^[#*\-\u2022\d.)\s]+", "", line).strip()
    if not cleaned:
        return None, ""

    # Handle inline "Skills: Python, FastAPI" or "Technical Skills - Python, SQL"
    if ":" in cleaned:
        left, right = cleaned.split(":", 1)
        left_norm = left.strip().lower()
        if left_norm in alias_map:
            return alias_map[left_norm], right.strip()

    # Handle headings like "Technical Skills — Languages & Tools" or "Projects | Selected"
    base_heading = re.split(r"\s+[|\u2014\-]\s+", cleaned, maxsplit=1)[0]
    normalized = base_heading.rstrip(":").strip().lower()
    if normalized in alias_map:
        return alias_map[normalized], ""

    return None, ""


def split_resume_sections(text: str) -> dict[str, str]:
    """Split resume text into recognized sections regardless of heading order."""
    alias_map = {
        alias.lower(): section
        for section, names in SECTION_ALIASES.items()
        for alias in names
    }

    sections: dict[str, list[str]] = {"summary": []}
    current_section = "summary"

    for line in text.splitlines():
        cleaned = line.strip()
        if not cleaned:
            sections.setdefault(current_section, []).append("")
            continue

        matched_section, inline_remainder = _match_section_heading(cleaned, alias_map)
        if matched_section:
            current_section = matched_section
            sections.setdefault(current_section, [])
            if inline_remainder:
                sections[current_section].append(inline_remainder)
            continue

        sections.setdefault(current_section, []).append(cleaned)

    return {
        name: "\n".join(lines).strip()
        for name, lines in sections.items()
        if any(line.strip() for line in lines)
    }


def extract_skills(text: str) -> list[str]:
    """Identify known technical skills in resume text."""
    return detect_skills(text)


def extract_resume_experience_years(
    experience_text: str,
    internships_text: str = "",
) -> float | None:
    """Estimate total years of experience from explicit years or date ranges."""
    combined = f"{experience_text}\n{internships_text}".strip()
    if not combined:
        return None

    explicit = re.findall(r"(?i)(\d+(?:\.\d+)?)\+?\s*years?\s+(?:of\s+)?experience", combined)
    if explicit:
        return max(float(v) for v in explicit)

    current_year = datetime.now().year
    ranges = re.findall(
        r"(?i)\b((?:19|20)\d{2})\s*[-\u2013\u2014to ]+\s*((?:19|20)\d{2}|present|current|now)\b",
        combined,
    )
    total_years = 0.0
    for start_str, end_str in ranges:
        start_yr = int(start_str)
        end_yr = current_year if end_str.lower() in {"present", "current", "now"} else int(end_str)
        if 1990 <= start_yr <= end_yr <= current_year + 1:
            total_years += max(0.5, float(end_yr - start_yr))

    return round(min(total_years, 45.0), 1) if total_years > 0 else None


def collect_skill_evidence(sections: dict[str, str], detected_skills: list[str]) -> dict[str, list[str]]:
    """Map each detected skill to the resume sections where evidence was found."""
    evidence: dict[str, list[str]] = {skill: [] for skill in detected_skills}
    for section_name, section_text in sections.items():
        if not section_text:
            continue
        section_skills = set(detect_skills(section_text))
        for skill in detected_skills:
            if skill in section_skills and section_name not in evidence[skill]:
                evidence[skill].append(section_name)
    return evidence


def extract_resume_profile(file_path: str) -> dict:
    """Extract a structured profile from a PDF or DOCX resume."""
    result = extract_resume_text(file_path)
    if not result.get("success"):
        return result

    text = result["text"]
    sections = split_resume_sections(text)
    extracted_skills = extract_skills(text)
    skill_evidence = collect_skill_evidence(sections, extracted_skills)
    experience_years = extract_resume_experience_years(
        sections.get("experience", ""),
        sections.get("internships", ""),
    )

    return {
        "success": True,
        "filename": result["filename"],
        "contact": extract_contact_info(text),
        "summary": sections.get("summary", ""),
        "education": sections.get("education", ""),
        "experience": sections.get("experience", ""),
        "internships": sections.get("internships", ""),
        "projects": sections.get("projects", ""),
        "skills": sections.get("skills", ""),
        "extracted_skills": extracted_skills,
        "skill_categories": categorize_skills(extracted_skills),
        "skill_evidence": skill_evidence,
        "extracted_experience_years": experience_years,
        "certifications": sections.get("certifications", ""),
        "other_sections": sections.get("summary", ""),
        "character_count": result["character_count"],
        "achievements": sections.get("achievements", ""),
        "coding_profiles": sections.get("coding_profiles", ""),
    }
