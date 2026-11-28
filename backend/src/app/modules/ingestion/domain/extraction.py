"""Text extraction and normalization for supported formats.

Errors raised here carry user-safe messages; anything else is reported generically.
"""

from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import dataclass

from app.modules.ingestion.domain.chunking import Block

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPACES = re.compile(r"[ \t ]+")
_HEADING_MD = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")


class ExtractionError(Exception):
    """A document problem whose message is safe to show to the user."""


@dataclass(frozen=True)
class ExtractedDocument:
    blocks: list[Block]
    page_count: int | None


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = _CONTROL.sub("", text)
    return _SPACES.sub(" ", text).strip()


def _paragraphs(text: str) -> list[str]:
    parts = re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n"))
    cleaned = (normalize_text(" ".join(p.split("\n"))) for p in parts)
    return [p for p in cleaned if p]


def extract_text_file(data: bytes, *, markdown: bool) -> ExtractedDocument:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ExtractionError("The text file is not valid UTF-8") from exc
    blocks: list[Block] = []
    section: str | None = None
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            blocks.append(Block(normalize_text(" ".join(paragraph)), None, section))
            paragraph.clear()

    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        heading = _HEADING_MD.match(line) if markdown else None
        if heading:
            flush()
            section = normalize_text(heading.group(1)) or section
            if section:
                blocks.append(Block(section, None, section))
        elif not line.strip():
            flush()
        else:
            paragraph.append(line)
    flush()
    blocks = [b for b in blocks if b.text]
    if not blocks:
        raise ExtractionError("The document contains no text")
    return ExtractedDocument(blocks, None)


def extract_pdf(data: bytes, *, max_pages: int) -> ExtractedDocument:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("Password-protected PDFs are not supported")
        total = len(reader.pages)
        if total > max_pages:
            raise ExtractionError(f"PDF has too many pages (limit {max_pages})")
        blocks: list[Block] = []
        for number, page in enumerate(reader.pages, start=1):
            for paragraph in _paragraphs(page.extract_text() or ""):
                blocks.append(Block(paragraph, number, None))
    except ExtractionError:
        raise
    except (PdfReadError, ValueError, KeyError, OSError) as exc:
        raise ExtractionError("The PDF could not be read; it may be damaged") from exc
    if not blocks:
        raise ExtractionError(
            "No extractable text found. Scanned PDFs need OCR, which is not supported."
        )
    return ExtractedDocument(blocks, total)


def extract_docx(data: bytes) -> ExtractedDocument:
    from docx import Document as DocxDocument

    try:
        document = DocxDocument(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001 - python-docx raises many unrelated types
        raise ExtractionError("The DOCX file could not be read; it may be damaged") from exc
    blocks: list[Block] = []
    section: str | None = None
    for paragraph in document.paragraphs:
        text = normalize_text(paragraph.text)
        if not text:
            continue
        style = (paragraph.style.name if paragraph.style is not None else "") or ""
        if style.lower().startswith(("heading", "title")):
            section = text
        blocks.append(Block(text, None, section))
    for table in document.tables:
        for row in table.rows:
            cells = [normalize_text(cell.text) for cell in row.cells]
            line = " | ".join(c for c in cells if c)
            if line:
                blocks.append(Block(line, None, section))
    if not blocks:
        raise ExtractionError("The document contains no text")
    return ExtractedDocument(blocks, None)


def extract(data: bytes, extension: str, *, max_pdf_pages: int) -> ExtractedDocument:
    if extension == "pdf":
        return extract_pdf(data, max_pages=max_pdf_pages)
    if extension == "docx":
        return extract_docx(data)
    if extension in {"txt", "md"}:
        return extract_text_file(data, markdown=extension == "md")
    raise ExtractionError("Unsupported file type")
