"""Generalized resume text extraction for PDF and DOCX documents."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from pypdf import PdfReader


def _clean_extracted_text(raw_text: str) -> str:
    """Normalize line endings and collapse excessive blank lines."""
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in normalized.splitlines()]
    cleaned_lines: list[str] = []
    blank_run = 0
    for line in lines:
        if not line:
            blank_run += 1
            if blank_run <= 1:
                cleaned_lines.append("")
        else:
            blank_run = 0
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


def _extract_docx_text(path: Path) -> str:
    """Extract text from paragraphs and tables in a DOCX resume."""
    document = Document(str(path))
    parts: list[str] = [
        paragraph.text.strip()
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    return "\n".join(parts)


def extract_resume_text(file_path: str) -> dict:
    """Extract readable text from a PDF or DOCX resume."""
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        return {"success": False, "error": "Resume file not found."}

    extension = path.suffix.lower()
    if extension not in {".pdf", ".docx"}:
        return {
            "success": False,
            "error": "Unsupported file type. Use PDF or DOCX.",
        }

    try:
        page_count = None
        if extension == ".pdf":
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                return {
                    "success": False,
                    "error": "The PDF is password-protected.",
                }

            page_count = len(reader.pages)
            raw_text = "\n".join(page.extract_text() or "" for page in reader.pages)
            text = _clean_extracted_text(raw_text)
            if not text and page_count > 0:
                return {
                    "success": False,
                    "error": (
                        "No extractable text found in the PDF. The document appears to be "
                        "scanned or image-only; OCR is not currently supported."
                    ),
                }
        else:
            text = _clean_extracted_text(_extract_docx_text(path))

        if not text:
            return {
                "success": False,
                "error": "No readable text found in the resume.",
            }

        result = {
            "success": True,
            "filename": path.name,
            "character_count": len(text),
            "text": text,
        }
        if page_count is not None:
            result["page_count"] = page_count
        return result

    except Exception as exc:
        return {
            "success": False,
            "error": f"Could not read resume: {exc}",
        }
