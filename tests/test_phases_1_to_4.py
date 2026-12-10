"""Regression tests verifying existing Phase 1-4 functionality."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from docx import Document

from career_assistant.agent import (
    analyze_resume_for_job,
    answer_evaluation_agent,
    career_planning_agent,
    interview_question_agent,
    resume_intelligence_agent,
    root_agent,
)
from career_assistant.career_report import generate_career_report
from career_assistant.job_matcher import detect_skills, match_job_description
from career_assistant.resume_parser import extract_resume_text
from career_assistant.resume_profile import extract_resume_profile


def _create_sample_docx_resume(path: Path) -> None:
    doc = Document()
    doc.add_paragraph("Alex Rivera")
    doc.add_paragraph("alex.rivera@example.com | +1-555-234-5678")
    doc.add_paragraph("Education")
    doc.add_paragraph("B.Tech in Computer Science")
    doc.add_paragraph("Skills")
    doc.add_paragraph("Python, SQL, FastAPI, Scikit-learn, Pandas, NumPy, Git")
    doc.add_paragraph("Projects")
    doc.add_paragraph("Demand IQ")
    doc.add_paragraph("- Built forecasting pipelines using Python, Pandas, and Scikit-learn.")
    doc.add_paragraph("- Exposed model predictions through FastAPI.")
    doc.save(path)


class TestPhases1To4(unittest.TestCase):
    def test_existing_specialists_preserved_on_root_agent(self) -> None:
        sub_agent_names = {agent.name for agent in root_agent.sub_agents}
        self.assertIn(career_planning_agent.name, sub_agent_names)
        self.assertIn(interview_question_agent.name, sub_agent_names)
        self.assertIn(answer_evaluation_agent.name, sub_agent_names)
        self.assertIn(resume_intelligence_agent.name, sub_agent_names)

    def test_resume_parser_and_profile_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            resume_path = Path(tmpdir) / "sample_resume.docx"
            _create_sample_docx_resume(resume_path)

            parsed = extract_resume_text(str(resume_path))
            self.assertTrue(parsed["success"])
            self.assertEqual(parsed["filename"], "sample_resume.docx")

            profile = extract_resume_profile(str(resume_path))
            self.assertTrue(profile["success"])
            self.assertEqual(profile["contact"]["email"], "alex.rivera@example.com")
            self.assertIn("Python", profile["extracted_skills"])
            self.assertIn("FastAPI", profile["extracted_skills"])
            self.assertIn("Demand IQ", profile["projects"])

    def test_resume_parser_rejects_unsupported_and_missing(self) -> None:
        missing = extract_resume_text("non_existent_resume.pdf")
        self.assertFalse(missing["success"])

        with tempfile.TemporaryDirectory() as tmpdir:
            txt_path = Path(tmpdir) / "resume.txt"
            txt_path.write_text("Python developer", encoding="utf-8")
            unsupported = extract_resume_text(str(txt_path))
            self.assertFalse(unsupported["success"])

    def test_job_matcher_and_career_report(self) -> None:
        jd = (
            "Looking for an AI Engineer proficient in Python, FastAPI, SQL, "
            "Docker, and Machine Learning."
        )
        detected = detect_skills(jd)
        self.assertIn("Python", detected)
        self.assertIn("Docker", detected)

        match = match_job_description(["Python", "FastAPI", "SQL"], jd)
        self.assertEqual(match["total_matched_skills"], 3)
        self.assertIn("Docker", match["missing_skills"])

        with tempfile.TemporaryDirectory() as tmpdir:
            resume_path = Path(tmpdir) / "sample_resume.docx"
            _create_sample_docx_resume(resume_path)

            report = generate_career_report(str(resume_path), jd)
            self.assertTrue(report["success"])
            self.assertEqual(report["resume_filename"], "sample_resume.docx")
            self.assertGreater(report["job_match"]["match_percentage"], 0)
            self.assertTrue(
                any(p["project"] == "Demand IQ" for p in report["relevant_projects"])
            )

            tool_report = analyze_resume_for_job(str(resume_path), jd)
            self.assertTrue(tool_report["success"])


if __name__ == "__main__":
    unittest.main()

