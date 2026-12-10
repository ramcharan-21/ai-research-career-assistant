"""Configurable text chunking utilities with metadata preservation."""

from __future__ import annotations

import hashlib

DEFAULT_CHUNK_SIZE = 500
DEFAULT_CHUNK_OVERLAP = 100


def compute_content_hash(text: str) -> str:
    """Compute a stable SHA-256 hash for document text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _find_split_boundary(text: str, start: int, max_end: int) -> int:
    """Prefer splitting near natural paragraph, sentence, or word boundaries."""
    if max_end >= len(text):
        return len(text)

    window = text[start:max_end]
    min_cut = len(window) // 2

    for separator in ("\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " "):
        idx = window.rfind(separator)
        if idx >= min_cut:
            return start + idx + len(separator)

    return max_end


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict]:
    """Split text into overlapping character chunks with positional metadata.

    Args:
        text: Input document text.
        chunk_size: Maximum character length of each chunk (must be > 0).
        chunk_overlap: Number of overlapping characters between adjacent chunks
            (must satisfy 0 <= chunk_overlap < chunk_size).

    Returns:
        A list of chunk dictionaries containing ``text``, ``chunk_index``,
        ``start_char``, and ``end_char``.
    """
    if not isinstance(chunk_size, int) or isinstance(chunk_size, bool) or chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer.")
    if (
        not isinstance(chunk_overlap, int)
        or isinstance(chunk_overlap, bool)
        or chunk_overlap < 0
        or chunk_overlap >= chunk_size
    ):
        raise ValueError("chunk_overlap must be >= 0 and strictly less than chunk_size.")

    cleaned = (text or "").strip()
    if not cleaned:
        return []

    chunks: list[dict] = []
    text_length = len(cleaned)
    start = 0

    while start < text_length:
        raw_end = min(start + chunk_size, text_length)
        end = _find_split_boundary(cleaned, start, raw_end)
        if end <= start:
            end = raw_end

        chunk_slice = cleaned[start:end].strip()
        if chunk_slice:
            chunks.append({
                "text": chunk_slice,
                "chunk_index": len(chunks),
                "start_char": start,
                "end_char": end,
            })

        if end >= text_length:
            break

        next_start = max(end - chunk_overlap, start + 1)
        # Advance past leading whitespace so overlap starts cleanly when possible
        while next_start < end and cleaned[next_start].isspace():
            next_start += 1
        if next_start >= end:
            next_start = max(end - chunk_overlap, start + 1)
        start = next_start

    return chunks


def chunk_document(
    document: dict,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[dict]:
    """Chunk a loaded document dictionary and attach source/chunk metadata."""
    if not document.get("success") or not document.get("text"):
        return []

    text = document["text"]
    raw_chunks = chunk_text(
        text=text,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    if not raw_chunks:
        return []

    source_name = document.get("relative_source") or document.get("filename") or "unknown"
    content_hash = compute_content_hash(text)
    total_chunks = len(raw_chunks)

    enriched_chunks: list[dict] = []
    for chunk in raw_chunks:
        chunk_idx = chunk["chunk_index"]
        chunk_id = f"{source_name}::{content_hash[:12]}::{chunk_idx}"
        enriched_chunks.append({
            "id": chunk_id,
            "text": chunk["text"],
            "metadata": {
                "source": document.get("filename", source_name),
                "relative_source": source_name,
                "source_path": document.get("source_path", ""),
                "file_type": document.get("file_type", ""),
                "chunk_index": chunk_idx,
                "total_chunks": total_chunks,
                "start_char": chunk["start_char"],
                "end_char": chunk["end_char"],
                "content_hash": content_hash,
                "chunk_size": chunk_size,
                "chunk_overlap": chunk_overlap,
            },
        })

    return enriched_chunks

