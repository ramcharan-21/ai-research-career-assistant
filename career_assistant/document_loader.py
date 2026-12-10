"""Document loading utilities for PDF, DOCX, TXT, and Markdown files."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".markdown"}


def _read_text_file(path: Path) -> str:
    """Read a plain text or Markdown file using UTF-8 with Windows fallback."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="cp1252", errors="replace")


def _read_pdf_file(path: Path) -> tuple[str | None, str | None]:
    """Extract text from a PDF file. Returns (text, error_message)."""
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        return None, f"The PDF '{path.name}' is password-protected."

    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(page.strip() for page in pages if page.strip()), None


def _read_docx_file(path: Path) -> str:
    """Extract text from paragraphs and tables in a DOCX file."""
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

    return "\n\n".join(parts)


def load_document(file_path: str) -> dict:
    """Load text and metadata from a supported knowledge document.

    Supported formats: PDF (.pdf), Word (.docx), Text (.txt), Markdown (.md, .markdown).
    """
    if not file_path or not str(file_path).strip():
        return {
            "success": False,
            "filename": "",
            "error": "No file path provided.",
        }

    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return {
            "success": False,
            "filename": path.name,
            "error": f"Document file not found: {file_path}",
        }

    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        return {
            "success": False,
            "filename": path.name,
            "file_type": extension,
            "unsupported": True,
            "error": (
                f"Unsupported file type '{extension}' for '{path.name}'. "
                "Supported formats: PDF, DOCX, TXT, and Markdown."
            ),
        }

    try:
        if extension == ".pdf":
            text, pdf_error = _read_pdf_file(path)
            if pdf_error:
                return {
                    "success": False,
                    "filename": path.name,
                    "file_type": extension,
                    "error": pdf_error,
                }
        elif extension == ".docx":
            text = _read_docx_file(path)
        else:
            text = _read_text_file(path)

        normalized_text = (text or "").strip()
        if not normalized_text:
            return {
                "success": False,
                "filename": path.name,
                "file_type": extension,
                "error": f"No readable text found in '{path.name}'.",
            }

        return {
            "success": True,
            "filename": path.name,
            "source_path": str(path.resolve()),
            "file_type": extension,
            "character_count": len(normalized_text),
            "text": normalized_text,
        }
    except Exception as exc:
        return {
            "success": False,
            "filename": path.name,
            "file_type": extension,
            "error": f"Could not read document '{path.name}': {exc}",
        }


def load_documents_from_directory(directory_path: str) -> dict:
    """Load all supported documents from a directory recursively.

    Returns loaded documents along with lists of unsupported and failed files so
    callers can handle partial failures and empty knowledge bases cleanly.
    """
    dir_path = Path(directory_path)
    if not dir_path.exists() or not dir_path.is_dir():
        return {
            "success": False,
            "directory": str(dir_path),
            "error": f"Knowledge base directory not found: {directory_path}",
            "documents": [],
            "unsupported_files": [],
            "failed_files": [],
        }

    files = sorted(p for p in dir_path.rglob("*") if p.is_file())
    documents: list[dict] = []
    unsupported_files: list[dict] = []
    failed_files: list[dict] = []

    for file_path in files:
        # Ignore hidden/system files such as .gitkeep or .DS_Store
        if file_path.name.startswith("."):
            continue

        result = load_document(str(file_path))
        if result.get("success"):
            # Preserve relative path inside knowledge_base as a readable source label
            try:
                rel_name = str(file_path.relative_to(dir_path)).replace("\\", "/")
            except ValueError:
                rel_name = result["filename"]
            result["relative_source"] = rel_name
            documents.append(result)
        elif result.get("unsupported"):
            unsupported_files.append({
                "filename": result["filename"],
                "file_type": result.get("file_type", ""),
                "error": result["error"],
            })
        else:
            failed_files.append({
                "filename": result.get("filename", file_path.name),
                "error": result.get("error", "Unknown document load error."),
            })

    return {
        "success": True,
        "directory": str(dir_path.resolve()),
        "total_files_scanned": len(files),
        "documents": documents,
        "unsupported_files": unsupported_files,
        "failed_files": failed_files,
    }

