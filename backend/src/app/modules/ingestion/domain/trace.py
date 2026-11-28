"""Builds the ingestion trace shown by the pipeline inspector. Pure: no I/O, no clock."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.modules.ingestion.domain.chunking import Chunk, ChunkingConfig

TRACE_VERSION = 1


def vector_preview(vector: Sequence[float], size: int) -> list[float]:
    return [round(float(v), 3) for v in vector[:size]]


def build_ingestion_trace(
    *,
    page_count: int | None,
    block_count: int,
    characters: int,
    chunks: Sequence[Chunk],
    vectors: Sequence[Sequence[float]],
    chunking: ChunkingConfig,
    embedding_model: str,
    embedding_dimensions: int,
    batch_size: int,
    timings_ms: dict[str, int],
    max_chunks: int,
    preview_size: int,
) -> dict[str, Any]:
    shown = list(zip(chunks, vectors, strict=True))[:max_chunks]
    return {
        "version": TRACE_VERSION,
        "extract": {
            "page_count": page_count,
            "blocks": block_count,
            "characters": characters,
            "ms": timings_ms.get("extract", 0),
        },
        "chunking": {
            "max_tokens": chunking.max_tokens,
            "overlap_tokens": chunking.overlap_tokens,
            "count": len(chunks),
            "ms": timings_ms.get("chunk", 0),
        },
        "embedding": {
            "model": embedding_model,
            "dimensions": embedding_dimensions,
            "batch_size": batch_size,
            "batches": -(-len(chunks) // batch_size) if batch_size else 0,
            "ms": timings_ms.get("embed", 0),
        },
        "chunks": [
            {
                "index": chunk.index,
                "page": chunk.page_number,
                "section": chunk.section_title,
                "tokens": chunk.token_count,
                "text": chunk.content,
                "vector_preview": vector_preview(vector, preview_size),
            }
            for chunk, vector in shown
        ],
        "chunks_total": len(chunks),
        "store": {"rows": len(chunks), "ms": timings_ms.get("store", 0)},
    }
