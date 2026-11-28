from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    chunk_index: int
    page_number: int | None
    section_title: str | None
    content: str
    similarity: float | None  # cosine similarity if it appeared in the vector results
    score: float  # fused RRF score


@dataclass(frozen=True)
class RetrievalResult:
    chunks: list[RetrievedChunk]
    best_similarity: float
    trace: dict[str, Any] | None = None  # filled only for the pipeline inspector
