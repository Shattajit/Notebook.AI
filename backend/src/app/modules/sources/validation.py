"""Upload validation: size, type, file signature and safe names. Pure functions."""

from __future__ import annotations

import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass

from app.shared.kernel.errors import AppError, UnsupportedMediaError

MIME_BY_EXTENSION = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
    "md": "text/markdown",
}
_UNSAFE = re.compile(r"[^\w.\- ()]+", re.UNICODE)


@dataclass(frozen=True)
class ValidatedUpload:
    extension: str
    mime_type: str
    safe_filename: str


def safe_filename(original: str, max_length: int = 200) -> str:
    """Strip any path, control characters and odd symbols from a user-supplied filename."""
    name = original.replace("\\", "/").rsplit("/", 1)[-1]
    name = unicodedata.normalize("NFKC", name)
    name = _UNSAFE.sub("_", name).strip(" .")
    if not name:
        name = "document"
    if len(name) > max_length:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: max_length - len(ext) - 1] + dot + ext) if dot else name[:max_length]
    return name


def _check_docx(data: bytes, max_uncompressed: int) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if "word/document.xml" not in names:
                raise UnsupportedMediaError("File is not a valid DOCX document")
            if sum(info.file_size for info in archive.infolist()) > max_uncompressed:
                raise UnsupportedMediaError("Document expands to an unsafe size")
    except zipfile.BadZipFile as exc:
        raise UnsupportedMediaError("File is not a valid DOCX document") from exc


def validate_upload(
    original_filename: str,
    data: bytes,
    *,
    allowed_extensions: list[str],
    max_bytes: int,
    max_uncompressed_bytes: int,
) -> ValidatedUpload:
    if not data:
        raise AppError("The uploaded file is empty", code="empty_file", status_code=422)
    if len(data) > max_bytes:
        raise AppError(
            f"File exceeds the {max_bytes // (1024 * 1024)} MB limit",
            code="payload_too_large",
            status_code=413,
        )
    name = safe_filename(original_filename)
    extension = name.rpartition(".")[2].lower() if "." in name else ""
    if extension not in allowed_extensions or extension not in MIME_BY_EXTENSION:
        raise UnsupportedMediaError(
            "Unsupported file type. Allowed: " + ", ".join(sorted(allowed_extensions))
        )
    if extension == "pdf":
        if not data.startswith(b"%PDF-"):
            raise UnsupportedMediaError("File content does not match a PDF")
    elif extension == "docx":
        if not data.startswith(b"PK\x03\x04"):
            raise UnsupportedMediaError("File content does not match a DOCX")
        _check_docx(data, max_uncompressed_bytes)
    else:  # txt, md
        if b"\x00" in data:
            raise UnsupportedMediaError("File content does not look like text")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnsupportedMediaError("Text files must be UTF-8 encoded") from exc
    return ValidatedUpload(extension, MIME_BY_EXTENSION[extension], name)
