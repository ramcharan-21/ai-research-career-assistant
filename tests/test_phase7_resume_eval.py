"""Phase 7.1 synthetic resume fixtures and precision/recall/F1 evaluation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from docx import Document

from career_assistant.career_report import generate_career_report
from career_assistant.job_matcher import detect_skills
from career_assistant.resume_parser import extract_resume_text
from career_assistant.resume_profile import extract_resume_profile

EVAL_OUTPUT_PATH = Path(__file__).resolve().parents[1] / "docs" / "phase7" / "resume_evaluation.json"


def _write_docx(path: Path, lines: list[str]) -> Path:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    doc.save(path)
    return path


def _build_scanned_pdf(path: Path) -> Path:
    """Create a valid 1-page PDF with an empty content stream (simulates scanned PDF)."""
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Length 0 >>\nstream\n\nendstream\nendobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    path.write_bytes(bytes(pdf))
    return path


SYNTHETIC_FIXTURES = [
    {
        "name": "fresher",
        "lines": [
            "Maya Lin",
            "maya.lin@example.com | +1-415-555-0192 | https://github.com/mayalin",
            "Career Objective",
            "Computer Science graduate seeking entry-level backend engineering role.",
            "Education",
            "B.S. Computer Science, State University (2025)",
            "Internships",
            "Software Intern, FinLab (2024 - 2024)",
            "- Built REST API endpoints in Python and FastAPI backed by PostgreSQL.",
            "Academic Projects",
            "Campus Transit Tracker | Python, FastAPI, Docker",
            "- Containerized real-time arrival service with Docker and Git.",
            "Technical Skills",
            "Python, FastAPI, PostgreSQL, Docker, Git, SQL",
        ],
        "expected_skills": {"Python", "FastAPI", "PostgreSQL", "Docker", "Git", "SQL", "REST APIs"},
        "jd": (
            "Junior Backend Engineer\n"
            "Required: Python, FastAPI, PostgreSQL, Docker, Git.\n"
            "Preferred: Redis, Kubernetes."
        ),
        "expected_matched": {"Python", "FastAPI", "PostgreSQL", "Docker", "Git"},
        "expected_missing": set(),
        "expected_projects": {"Campus Transit Tracker | Python, FastAPI, Docker"},
    },
    {
        "name": "experienced_swe",
        "lines": [
            "David Chen",
            "david.chen@example.com | https://www.linkedin.com/in/davidchen",
            "Professional Summary",
            "6 years of experience building distributed backend services.",
            "Work Experience",
            "Senior Software Engineer, CloudScale (2021 - Present)",
            "- Architected Go and Python microservices deployed on AWS and Kubernetes.",
            "- Managed Redis caching and PostgreSQL sharding with CI/CD pipelines.",
            "Software Engineer, DataCore (2019 - 2021)",
            "- Built Java Spring Boot services and GraphQL gateways.",
            "Key Projects",
            "Distributed Rate Limiter",
            "- Built token-bucket limiter in Go and Redis deployed with Docker.",
            "Tech Stack",
            "Go, Python, Java, Spring Boot, PostgreSQL, Redis, AWS, Kubernetes, Docker, CI/CD, GraphQL",
        ],
        "expected_skills": {
            "Go",
            "Python",
            "Java",
            "Spring Boot",
            "PostgreSQL",
            "Redis",
            "AWS",
            "Kubernetes",
            "Docker",
            "CI/CD",
            "GraphQL",
        },
        "jd": (
            "Staff Backend Engineer (4+ years experience)\n"
            "Required: Go, Python, PostgreSQL, Redis, AWS, Kubernetes.\n"
            "Preferred: Terraform."
        ),
        "expected_matched": {"Go", "Python", "PostgreSQL", "Redis", "AWS", "Kubernetes"},
        "expected_missing": set(),
        "expected_projects": {"Distributed Rate Limiter"},
    },
    {
        "name": "ai_ml_engineer",
        "lines": [
            "Priya Nair",
            "priya.nair@example.com",
            "Profile",
            "Applied AI Engineer specializing in RAG and LLM evaluation.",
            "Professional Experience",
            "ML Engineer, VectorWorks (2022 - Present)",
            "- Built Retrieval-Augmented Generation pipelines using ChromaDB, Sentence Transformers, and PyTorch.",
            "- Deployed FastAPI inference APIs with Gemini API and Google ADK.",
            "Selected Projects",
            "Clinical RAG Assistant",
            "- Implemented hybrid search over FAISS and ChromaDB using Hugging Face transformers.",
            "Core Competencies",
            "Python, PyTorch, TensorFlow, Scikit-learn, Hugging Face, Sentence Transformers, ChromaDB, FAISS, FastAPI, RAG, Google ADK, Gemini API",
        ],
        "expected_skills": {
            "Python",
            "PyTorch",
            "TensorFlow",
            "Scikit-learn",
            "Hugging Face",
            "Sentence Transformers",
            "ChromaDB",
            "FAISS",
            "FastAPI",
            "RAG",
            "Large Language Models",
            "Google ADK",
            "Gemini API",
        },
        "jd": (
            "AI/ML Engineer (2+ years experience)\n"
            "Required: Python, PyTorch, RAG, ChromaDB, FastAPI.\n"
            "Preferred: LangChain, Docker."
        ),
        "expected_matched": {"Python", "PyTorch", "RAG", "ChromaDB", "FastAPI"},
        "expected_missing": set(),
        "expected_projects": {"Clinical RAG Assistant"},
    },
    {
        "name": "fullstack_developer",
        "lines": [
            "Lucas Alvarez",
            "lucas.alvarez@example.com",
            "Skills: TypeScript, JavaScript, React, Next.js, Node.js, Tailwind CSS, PostgreSQL, Docker, Git",
            "Projects",
            "SaaS Billing Portal",
            "- Built frontend in React, TypeScript, and Tailwind CSS with Node.js and PostgreSQL backend.",
        ],
        "expected_skills": {
            "TypeScript",
            "JavaScript",
            "React",
            "Next.js",
            "Node.js",
            "Tailwind CSS",
            "PostgreSQL",
            "Docker",
            "Git",
            "CSS",
        },
        "jd": (
            "Full-Stack Engineer\n"
            "Required: TypeScript, React, Node.js, PostgreSQL, Docker.\n"
            "Preferred: GraphQL."
        ),
        "expected_matched": {"TypeScript", "React", "Node.js", "PostgreSQL", "Docker"},
        "expected_missing": set(),
        "expected_projects": {"SaaS Billing Portal"},
    },
    {
        "name": "data_analyst",
        "lines": [
            "Sofia Martinez",
            "sofia.m@example.com",
            "Technical Skills",
            "SQL, Python, Pandas, NumPy, Tableau, Power BI, RStudio, Airflow",
            "Projects",
            "Revenue Churn Dashboard",
            "- Modeled cohort retention in SQL and Pandas; visualized KPIs in Tableau and Power BI.",
        ],
        "expected_skills": {"SQL", "Python", "Pandas", "NumPy", "Tableau", "Power BI", "R", "Airflow"},
        "jd": (
            "Senior Data Analyst\n"
            "Required: SQL, Python, Pandas, Tableau, Power BI, Apache Spark.\n"
        ),
        "expected_matched": {"SQL", "Python", "Pandas", "Tableau", "Power BI"},
        "expected_missing": {"Apache Spark"},
        "expected_projects": {"Revenue Churn Dashboard"},
    },
    {
        "name": "missing_sections",
        "lines": [
            "RESUME",
            "Samira Khan",
            "samira@example.com",
            "Python, SQL, Pandas, Scikit-learn, Git",
        ],
        "expected_skills": {"Python", "SQL", "Pandas", "Scikit-learn", "Git"},
        "jd": "Data Scientist requiring Python, SQL, PyTorch, Docker.",
        "expected_matched": {"Python", "SQL"},
        "expected_missing": {"PyTorch", "Docker"},
        "expected_projects": set(),
    },
    {
        "name": "unconventional_headings",
        "lines": [
            "Elena Rostova",
            "elena@example.com",
            "## Tools and Technologies",
            "Languages: C, C++, Python, Rust",
            "1. Notable Projects",
            "### Telemetry Engine",
            "* Built low-latency parser in C++ and Rust with Pytest integration.",
            "Developer Profiles",
            "https://github.com/erostova",
        ],
        "expected_skills": {"C", "C++", "Python", "Rust", "Pytest"},
        "jd": "Systems Engineer requiring C++, Rust, Python, Linux.",
        "expected_matched": {"C++", "Rust", "Python"},
        "expected_missing": {"Linux"},
        "expected_projects": {"Telemetry Engine"},
    },
    {
        "name": "false_match_guard",
        "lines": [
            "Noah Brooks",
            "noah@example.com",
            "Overview",
            "We go to production quickly and verify Section C compliance and Vitamin C logistics.",
            "R&D initiatives use JavaScript and CSS for web interfaces.",
            "Tech Stack",
            "JavaScript, CSS, HTML, React",
        ],
        "expected_skills": {"JavaScript", "CSS", "HTML", "React"},
        "jd": "Frontend Engineer requiring JavaScript, React, CSS, HTML.",
        "expected_matched": {"JavaScript", "React", "CSS", "HTML"},
        "expected_missing": set(),
        "expected_projects": set(),
    },
]


class TestPhase7ResumeEvaluation(unittest.TestCase):
    def test_scanned_pdf_returns_informative_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = _build_scanned_pdf(Path(tmpdir) / "scanned.pdf")
            res = extract_resume_text(str(pdf_path))
            self.assertFalse(res["success"])
            self.assertIn("scanned", res["error"].lower())

    def test_false_positive_protection(self) -> None:
        text = (
            "We go to production after Section C review and R&D planning. "
            "Built UI with JavaScript, CSS, and HTML."
        )
        detected = set(detect_skills(text))
        self.assertEqual(detected, {"JavaScript", "CSS", "HTML"})
        self.assertNotIn("Java", detected)
        self.assertNotIn("C", detected)
        self.assertNotIn("Go", detected)
        self.assertNotIn("R", detected)

    def test_synthetic_resume_evaluation_and_metrics_export(self) -> None:
        total_tp = 0
        total_fp = 0
        total_fn = 0
        fixture_results = []

        with tempfile.TemporaryDirectory() as tmpdir:
            for item in SYNTHETIC_FIXTURES:
                path = _write_docx(Path(tmpdir) / f"{item['name']}.docx", item["lines"])
                profile = extract_resume_profile(str(path))
                self.assertTrue(profile["success"], msg=item["name"])

                predicted_skills = set(profile["extracted_skills"])
                expected_skills = item["expected_skills"]

                tp = len(predicted_skills & expected_skills)
                fp = len(predicted_skills - expected_skills)
                fn = len(expected_skills - predicted_skills)
                total_tp += tp
                total_fp += fp
                total_fn += fn

                precision = round(tp / (tp + fp), 4) if (tp + fp) else 1.0
                recall = round(tp / (tp + fn), 4) if (tp + fn) else 1.0
                f1 = (
                    round(2 * precision * recall / (precision + recall), 4)
                    if (precision + recall)
                    else 0.0
                )

                report = generate_career_report(str(path), item["jd"])
                self.assertTrue(report["success"], msg=item["name"])
                jm = report["job_match"]

                self.assertEqual(set(jm["matched_skills"]), item["expected_matched"], msg=item["name"])
                self.assertEqual(set(jm["missing_skills"]), item["expected_missing"], msg=item["name"])
                self.assertEqual(
                    {p["project"] for p in report["relevant_projects"]},
                    item["expected_projects"],
                    msg=item["name"],
                )
                self.assertIn("not a complete ats score", report["score_note"].lower())

                fixture_results.append({
                    "fixture": item["name"],
                    "precision": precision,
                    "recall": recall,
                    "f1": f1,
                    "predicted_skills": sorted(predicted_skills),
                    "expected_skills": sorted(expected_skills),
                    "keyword_coverage_pct": jm["match_percentage"],
                    "weighted_match_score": jm["weighted_match_score"],
                    "experience_alignment": jm["experience_alignment"],
                    "relevant_projects": [p["project"] for p in report["relevant_projects"]],
                })

        micro_precision = round(total_tp / (total_tp + total_fp), 4)
        micro_recall = round(total_tp / (total_tp + total_fn), 4)
        micro_f1 = round(2 * micro_precision * micro_recall / (micro_precision + micro_recall), 4)

        self.assertEqual(micro_precision, 1.0)
        self.assertEqual(micro_recall, 1.0)
        self.assertEqual(micro_f1, 1.0)

        EVAL_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        EVAL_OUTPUT_PATH.write_text(
            json.dumps(
                {
                    "summary": {
                        "total_fixtures": len(SYNTHETIC_FIXTURES),
                        "micro_precision": micro_precision,
                        "micro_recall": micro_recall,
                        "micro_f1": micro_f1,
                        "total_tp": total_tp,
                        "total_fp": total_fp,
                        "total_fn": total_fn,
                    },
                    "fixtures": fixture_results,
                },
                indent=2,
            ),
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()

