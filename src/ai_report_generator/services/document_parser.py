"""Parse uploaded financial context documents into plain text for LLM extraction."""

from __future__ import annotations

import io
from pathlib import Path

import pymupdf
import pandas as pd

SUPPORTED_EXTENSIONS = {".pdf", ".csv", ".txt"}


class UnsupportedDocumentError(ValueError):
    pass


def parse_upload(filename: str, content: bytes, max_chars: int = 120_000) -> str:
    """Convert an uploaded file into a text blob suitable for Gemini."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedDocumentError(
            f"Unsupported file type '{ext}'. Allowed: PDF, CSV, TXT."
        )

    if ext == ".pdf":
        text = _parse_pdf(content)
    elif ext == ".csv":
        text = _parse_csv(content)
    else:
        text = _parse_txt(content)

    text = text.strip()
    if not text:
        raise UnsupportedDocumentError("Document contained no extractable text.")

    if len(text) > max_chars:
        text = text[:max_chars] + "\n\n[Document truncated for model context limits.]"
    return text


def _parse_pdf(content: bytes) -> str:
    parts: list[str] = []
    with pymupdf.open(stream=content, filetype="pdf") as doc:
        for i, page in enumerate(doc, start=1):
            page_text = page.get_text("text") or ""
            if page_text.strip():
                parts.append(f"--- Page {i} ---\n{page_text}")
    return "\n\n".join(parts)


def _parse_csv(content: bytes) -> str:
    # Try utf-8 then latin-1 for messy exports.
    for encoding in ("utf-8", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(content), encoding=encoding)
            break
        except Exception:
            df = None
    if df is None:
        raise UnsupportedDocumentError("Could not parse CSV file.")

    buffer = io.StringIO()
    buffer.write("CSV financial data summary\n")
    buffer.write(f"Rows: {len(df)}, Columns: {list(df.columns)}\n\n")
    buffer.write(df.to_csv(index=False))
    # Also include a head preview for the model.
    buffer.write("\n\nPreview (first 50 rows):\n")
    buffer.write(df.head(50).to_string(index=False))
    return buffer.getvalue()


def _parse_txt(content: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")
