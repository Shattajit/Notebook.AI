from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    notebook_id: uuid.UUID
    filename: str
    mime_type: str
    file_size: int
    processing_status: str
    processing_error: str | None
    page_count: int | None
    created_at: datetime
    updated_at: datetime


class DocumentStatusOut(BaseModel):
    id: uuid.UUID
    processing_status: str
    processing_error: str | None
    attempts: int = 0


class PreviewChunk(BaseModel):
    id: uuid.UUID
    chunk_index: int
    page_number: int | None
    section_title: str | None
    content: str


class DocumentPreview(BaseModel):
    document: DocumentOut
    chunks: list[PreviewChunk]
