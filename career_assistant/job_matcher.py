"""Skill detection, categorization, and transparent job description matching."""

from __future__ import annotations

import re

# Single source of truth for categorized technical skills and aliases.
# "sensitive_terms" holds aliases that require case-sensitive / non-prose guards
# (for example: Go, C, R) to avoid matching ordinary English words or substrings.
SKILL_CATALOG: dict[str, dict[str, dict]] = {
    "Programming Languages": {
        "Python": {"aliases": ["python", "python3"]},
        "Java": {"aliases": ["java"]},
        "JavaScript": {"aliases": ["javascript", "js"]},
        "TypeScript": {"aliases": ["typescript", "ts"]},
        "C++": {"aliases": ["c++", "cpp"]},
        "C#": {"aliases": ["c#", "csharp"]},
        "C": {"aliases": [], "sensitive": ["C"]},
        "Go": {"aliases": ["golang"], "sensitive": ["Go"]},
        "Rust": {"aliases": ["rust"]},
        "R": {"aliases": ["rstudio"], "sensitive": ["R"]},
        "SQL": {"aliases": ["sql", "t-sql", "pl/sql"]},
        "Bash": {"aliases": ["bash", "shell scripting"]},
    },
    "Frameworks & APIs": {
        "FastAPI": {"aliases": ["fastapi"]},
        "Django": {"aliases": ["django"]},
        "Flask": {"aliases": ["flask"]},
        "React": {"aliases": ["react", "react.js", "reactjs"]},
        "Next.js": {"aliases": ["next.js", "nextjs"]},
        "Node.js": {"aliases": ["node.js", "nodejs"]},
        "Express.js": {"aliases": ["express.js", "expressjs"]},
        "Spring Boot": {"aliases": ["spring boot"]},
        "Tailwind CSS": {"aliases": ["tailwind css", "tailwindcss"]},
        "Bootstrap": {"aliases": ["bootstrap"]},
        "HTML": {"aliases": ["html", "html5"]},
        "CSS": {"aliases": ["css", "css3"]},
        "REST APIs": {"aliases": ["rest api", "rest apis", "restful api", "restful apis"]},
        "GraphQL": {"aliases": ["graphql"]},
        "SQLAlchemy": {"aliases": ["sqlalchemy"]},
        "Alembic": {"aliases": ["alembic"]},
    },
    "Databases & Vector Stores": {
        "PostgreSQL": {"aliases": ["postgresql", "postgres"]},
        "MySQL": {"aliases": ["mysql"]},
        "MongoDB": {"aliases": ["mongodb"]},
        "Redis": {"aliases": ["redis"]},
        "ChromaDB": {"aliases": ["chromadb", "chroma"]},
        "FAISS": {"aliases": ["faiss"]},
        "Pinecone": {"aliases": ["pinecone"]},
        "pgvector": {"aliases": ["pgvector"]},
        "Elasticsearch": {"aliases": ["elasticsearch"]},
        "Firebase": {"aliases": ["firebase"]},
    },
    "Cloud & DevOps": {
        "AWS": {"aliases": ["aws", "amazon web services"]},
        "GCP": {"aliases": ["gcp", "google cloud", "google cloud platform"]},
        "Azure": {"aliases": ["azure", "microsoft azure"]},
        "Docker": {"aliases": ["docker"]},
        "Kubernetes": {"aliases": ["kubernetes", "k8s"]},
        "Terraform": {"aliases": ["terraform"]},
        "CI/CD": {"aliases": ["ci/cd", "ci-cd", "github actions"]},
        "Linux": {"aliases": ["linux", "ubuntu"]},
    },
    "AI / ML & Data": {
        "Machine Learning": {"aliases": ["machine learning"]},
        "Deep Learning": {"aliases": ["deep learning"]},
        "Natural Language Processing": {"aliases": ["natural language processing", "nlp"]},
        "Computer Vision": {"aliases": ["computer vision", "opencv"]},
        "Generative AI": {"aliases": ["generative ai", "genai"]},
        "RAG": {"aliases": ["retrieval-augmented generation", "retrieval augmented generation"], "sensitive": ["RAG"]},
        "Large Language Models": {"aliases": ["large language models", "large language model", "llms", "llm"]},
        "Google ADK": {"aliases": ["google adk", "agent development kit"]},
        "Gemini API": {"aliases": ["gemini api"]},
        "LangChain": {"aliases": ["langchain"]},
        "PyTorch": {"aliases": ["pytorch"]},
        "TensorFlow": {"aliases": ["tensorflow"]},
        "Keras": {"aliases": ["keras"]},
        "Scikit-learn": {"aliases": ["scikit-learn", "sklearn"]},
        "Hugging Face": {"aliases": ["hugging face", "huggingface", "transformers"]},
        "Sentence Transformers": {"aliases": ["sentence transformers", "sentence-transformers"]},
        "XGBoost": {"aliases": ["xgboost"]},
        "Artificial Neural Networks": {"aliases": ["artificial neural networks", "ann"]},
        "Reinforcement Learning": {"aliases": ["reinforcement learning"]},
        "Pandas": {"aliases": ["pandas"]},
        "NumPy": {"aliases": ["numpy"]},
        "Apache Spark": {"aliases": ["apache spark", "pyspark", "spark"]},
        "Airflow": {"aliases": ["apache airflow", "airflow"]},
        "Tableau": {"aliases": ["tableau"]},
        "Power BI": {"aliases": ["power bi"]},
        "Data Structures and Algorithms": {"aliases": ["data structures and algorithms", "dsa"]},
    },
    "Developer Tools": {
        "Git": {"aliases": ["git"]},
        "GitHub": {"aliases": ["github"]},
        "Pytest": {"aliases": ["pytest"]},
        "Android Studio": {"aliases": ["android studio"]},
    },
}

SKILL_ALIASES: dict[str, list[str]] = {
    skill: (spec.get("aliases", []) + spec.get("sensitive", []))
    for category_skills in SKILL_CATALOG.values()
    for skill, spec in category_skills.items()
}

SKILL_TO_CATEGORY: dict[str, str] = {
    skill: category
    for category, category_skills in SKILL_CATALOG.items()
    for skill in category_skills
}

_PROSE_FOLLOWERS_FOR_GO = re.compile(
    r"^\s+(?:to|for|ahead|through|beyond|with|into|on|back|out|up|down)\b",
    re.IGNORECASE,
)
_FALSE_C_PREFIX = re.compile(
    r"\b(?:section|option|part|grade|type|class|vitamin|appendix|figure|table)\s+$",
    re.IGNORECASE,
)


def _match_sensitive_token(raw_text: str, token: str) -> bool:
    """Match case-sensitive short technical tokens while avoiding prose false positives."""
    pattern = re.compile(rf"(?<![A-Za-z0-9_.+#]){re.escape(token)}(?![A-Za-z0-9_.+#])")
    for match in pattern.finditer(raw_text):
        before = raw_text[max(0, match.start() - 20) : match.start()]
        after = raw_text[match.end() : match.end() + 20]
        if token == "Go" and _PROSE_FOLLOWERS_FOR_GO.match(after):
            continue
        if token == "C":
            if after.startswith(("++", "#", "&")) or _FALSE_C_PREFIX.search(before):
                continue
        if token == "R":
            if after.startswith("&"):
                continue
            # Require technical list / language context for standalone 'R'
            in_list_context = (
                before.rstrip().endswith((",", "/", "|", ":", "("))
                or after.lstrip().startswith((",", "/", ")", "|"))
                or bool(re.match(r"^\s*(?:programming|language|studio)\b", after, re.IGNORECASE))
            )
            if not in_list_context:
                continue
        return True
    return False


def detect_skills(text: str) -> list[str]:
    """Find recognized, deduplicated skills in text with boundary validation."""
    if not text or not text.strip():
        return []

    normalized_text = text.lower()
    found_skills: list[str] = []
    seen: set[str] = set()

    for category_skills in SKILL_CATALOG.values():
        for skill, spec in category_skills.items():
            matched = False
            for alias in spec.get("aliases", []):
                pattern = (
                    r"(?<![a-z0-9+#.])"
                    + re.escape(alias.lower())
                    + r"(?![a-z0-9+#]|\.[a-z0-9])"
                )
                if re.search(pattern, normalized_text):
                    matched = True
                    break

            if not matched:
                for token in spec.get("sensitive", []):
                    if _match_sensitive_token(text, token):
                        matched = True
                        break

            if matched and skill not in seen:
                seen.add(skill)
                found_skills.append(skill)

    return found_skills


def categorize_skills(skills: list[str]) -> dict[str, list[str]]:
    """Group detected skills into standardized technical categories."""
    grouped: dict[str, list[str]] = {}
    for skill in skills:
        category = SKILL_TO_CATEGORY.get(skill, "Other")
        grouped.setdefault(category, []).append(skill)
    return grouped


def split_job_description_requirements(job_description: str) -> tuple[str, str]:
    """Separate explicit required/core sections from preferred/nice-to-have lines."""
    required_lines: list[str] = []
    preferred_lines: list[str] = []
    current_bucket = "required"

    preferred_header = re.compile(
        r"^\s*(?:preferred|nice to have|bonus|good to have|plus|optional)\b",
        re.IGNORECASE,
    )
    required_header = re.compile(
        r"^\s*(?:required|must have|minimum qualifications|core skills|qualifications|responsibilities)\b",
        re.IGNORECASE,
    )
    inline_preferred = re.compile(
        r"\b(?:preferred|nice to have|bonus|optional|plus)\s*[:\-]",
        re.IGNORECASE,
    )

    for line in job_description.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if preferred_header.match(stripped):
            current_bucket = "preferred"
            preferred_lines.append(stripped)
            continue
        if required_header.match(stripped):
            current_bucket = "required"
            required_lines.append(stripped)
            continue
        if inline_preferred.search(stripped):
            preferred_lines.append(stripped)
            continue

        if current_bucket == "preferred":
            preferred_lines.append(stripped)
        else:
            required_lines.append(stripped)

    return "\n".join(required_lines), "\n".join(preferred_lines)


def extract_required_experience_years(job_description: str) -> float | None:
    """Extract minimum required years of experience when explicitly stated in JD."""
    matches = re.findall(
        r"(?i)(\d+(?:\.\d+)?)\s*(?:\+|-\s*\d+(?:\.\d+)?)?\s*years?\s+(?:of\s+)?(?:[\w/]+\s+){0,3}experience",
        job_description,
    )
    if not matches:
        matches = re.findall(r"(?i)(?:minimum|at least)\s+(\d+(?:\.\d+)?)\s*\+?\s*years?", job_description)
    if not matches:
        return None
    try:
        return max(float(val) for val in matches)
    except ValueError:
        return None


def match_job_description(
    resume_skills: list[str],
    job_description: str,
    skill_evidence: dict[str, list[str]] | None = None,
    resume_experience_years: float | None = None,
) -> dict:
    """Compare resume skills with required and preferred skills in a job description."""
    required_text, preferred_text = split_job_description_requirements(job_description)

    required_skills = detect_skills(required_text)
    all_jd_skills = detect_skills(job_description)
    if not required_skills:
        required_skills = all_jd_skills

    preferred_skills = [
        skill for skill in detect_skills(preferred_text) if skill not in required_skills
    ]

    normalized_resume_skills = {skill.strip().lower() for skill in resume_skills}

    matched_skills = [
        skill for skill in required_skills if skill.lower() in normalized_resume_skills
    ]
    missing_skills = [
        skill for skill in required_skills if skill.lower() not in normalized_resume_skills
    ]

    matched_preferred = [
        skill for skill in preferred_skills if skill.lower() in normalized_resume_skills
    ]
    missing_preferred = [
        skill for skill in preferred_skills if skill.lower() not in normalized_resume_skills
    ]

    total_required = len(required_skills)
    keyword_coverage = (
        round(len(matched_skills) / total_required * 100, 2) if total_required else 0.0
    )

    if preferred_skills:
        preferred_coverage = round(len(matched_preferred) / len(preferred_skills) * 100, 2)
        weighted_score = round(0.80 * keyword_coverage + 0.20 * preferred_coverage, 2)
        scoring_formula = (
            "0.80 * required_skill_coverage_pct + 0.20 * preferred_skill_coverage_pct"
        )
    else:
        weighted_score = keyword_coverage
        scoring_formula = "1.00 * required_skill_coverage_pct (no explicit preferred skills listed)"

    required_exp = extract_required_experience_years(job_description)
    if required_exp is None or resume_experience_years is None:
        experience_alignment = "unspecified"
    elif resume_experience_years >= required_exp:
        experience_alignment = "meets_requirement"
    else:
        experience_alignment = "below_requirement"

    return {
        "success": True,
        "required_skills": required_skills,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "preferred_skills": preferred_skills,
        "matched_preferred_skills": matched_preferred,
        "missing_preferred_skills": missing_preferred,
        "total_required_skills": total_required,
        "total_matched_skills": len(matched_skills),
        # Preserved backward-compatible keyword coverage percentage
        "match_percentage": keyword_coverage,
        "weighted_match_score": weighted_score,
        "scoring_formula": scoring_formula,
        "required_experience_years": required_exp,
        "candidate_experience_years": resume_experience_years,
        "experience_alignment": experience_alignment,
        "skill_categories": categorize_skills(matched_skills),
        "skill_evidence": {
            skill: (skill_evidence or {}).get(skill, [])
            for skill in matched_skills
        },
    }
