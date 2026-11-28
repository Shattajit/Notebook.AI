"""Hybrid retrieval: pgvector similarity + PostgreSQL full-text search fused with RRF.

Every query is filtered by notebook_id and only reads COMPLETED documents, so partially
processed or foreign data can never be retrieved.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.domain.ranking import (
    keyword_terms,
    reciprocal_rank_fusion,
    to_or_tsquery,
)
from app.modules.knowledge.domain.types import RetrievalResult, RetrievedChunk
from app.modules.knowledge.models import DocumentChunk
from app.modules.sources.models import Document, DocumentStatus


async def hybrid_retrieve(
    session: AsyncSession,
    *,
    notebook_id: uuid.UUID,
    question: str,
    query_embedding: list[float],
    top_k: int,
    candidates: int,
    rrf_k: int,
    trace_size: int = 0,
) -> RetrievalResult:
    """trace_size > 0 also returns what each search saw (pipeline inspector); 0 costs nothing."""
    completed = Document.processing_status == DocumentStatus.COMPLETED.value
    distance = DocumentChunk.embedding.cosine_distance(query_embedding)

    vector_rows = (
        await session.execute(
            select(DocumentChunk.id, (literal(1.0) - distance).label("similarity"))
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(DocumentChunk.notebook_id == notebook_id, completed)
            .order_by(distance)
            .limit(candidates)
        )
    ).all()
    similarities = {row.id: float(row.similarity) for row in vector_rows}
    rankings: list[list[uuid.UUID]] = [[row.id for row in vector_rows]]
    keyword_ids: list[uuid.UUID] = []

    tsquery_text = to_or_tsquery(question)
    if tsquery_text:
        ts_query = func.to_tsquery("english", tsquery_text)
        rank = func.ts_rank_cd(DocumentChunk.content_tsv, ts_query)
        fts_rows = (
            await session.execute(
                select(DocumentChunk.id)
                .join(Document, Document.id == DocumentChunk.document_id)
                .where(
                    DocumentChunk.notebook_id == notebook_id,
                    completed,
                    DocumentChunk.content_tsv.op("@@")(ts_query),
                )
                .order_by(rank.desc())
                .limit(candidates)
            )
        ).all()
        keyword_ids = [row.id for row in fts_rows]
        rankings.append(keyword_ids)

    fused_all = reciprocal_rank_fusion(rankings, k=rrf_k)
    fused = fused_all[:top_k]
    trace = (
        await _build_trace(
            session,
            notebook_id=notebook_id,
            question=question,
            vector_rows=[(row.id, float(row.similarity)) for row in vector_rows],
            keyword_ids=keyword_ids,
            fused_all=fused_all,
            top_k=top_k,
            candidates=candidates,
            rrf_k=rrf_k,
            size=trace_size,
        )
        if trace_size > 0
        else None
    )
    if not fused:
        return RetrievalResult([], 0.0, trace)

    ids = [chunk_id for chunk_id, _ in fused]
    rows = (
        await session.execute(
            select(DocumentChunk, Document.filename)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(DocumentChunk.id.in_(ids), DocumentChunk.notebook_id == notebook_id)
        )
    ).all()
    by_id = {chunk.id: (chunk, name) for chunk, name in rows}
    chunks: list[RetrievedChunk] = []
    for chunk_id, score in fused:
        if chunk_id not in by_id:
            continue
        chunk, name = by_id[chunk_id]
        chunks.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                document_name=name,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                section_title=chunk.section_title,
                content=chunk.content,
                similarity=similarities.get(chunk.id),
                score=score,
            )
        )
    best = max(similarities.values(), default=0.0)
    return RetrievalResult(chunks, best, trace)


def _snippet(text: str, limit: int = 140) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


async def _build_trace(
    session: AsyncSession,
    *,
    notebook_id: uuid.UUID,
    question: str,
    vector_rows: list[tuple[uuid.UUID, float]],
    keyword_ids: list[uuid.UUID],
    fused_all: list[tuple[uuid.UUID, float]],
    top_k: int,
    candidates: int,
    rrf_k: int,
    size: int,
) -> dict[str, Any]:
    """Describe both searches and the fusion using the same rows the answer was built from."""
    vector_shown = vector_rows[:size]
    keyword_shown = keyword_ids[:size]
    fused_shown = fused_all[:size]
    wanted = {i for i, _ in vector_shown} | set(keyword_shown) | {i for i, _ in fused_shown}
    info: dict[uuid.UUID, tuple[str, int | None, str]] = {}
    if wanted:
        rows = (
            await session.execute(
                select(
                    DocumentChunk.id,
                    Document.filename,
                    DocumentChunk.page_number,
                    DocumentChunk.content,
                )
                .join(Document, Document.id == DocumentChunk.document_id)
                .where(DocumentChunk.id.in_(wanted), DocumentChunk.notebook_id == notebook_id)
            )
        ).all()
        info = {r.id: (r.filename, r.page_number, _snippet(r.content)) for r in rows}

    vector_rank = {chunk_id: pos for pos, (chunk_id, _) in enumerate(vector_rows, start=1)}
    keyword_rank = {chunk_id: pos for pos, chunk_id in enumerate(keyword_ids, start=1)}
    similarity = dict(vector_rows)

    def describe(chunk_id: uuid.UUID) -> dict[str, Any]:
        name, page, snippet = info.get(chunk_id, ("", None, ""))
        return {"document": name, "page": page, "snippet": snippet}

    return {
        "candidates": candidates,
        "vector": [
            {"rank": pos, "similarity": round(sim, 3), **describe(chunk_id)}
            for pos, (chunk_id, sim) in enumerate(vector_shown, start=1)
        ],
        "keyword": {
            "terms": keyword_terms(question),
            "total_hits": len(keyword_ids),
            "hits": [
                {"rank": pos, **describe(chunk_id)}
                for pos, chunk_id in enumerate(keyword_shown, start=1)
            ],
        },
        "fusion": {
            "k": rrf_k,
            "kept": top_k,
            "ranking": [
                {
                    "rank": pos,
                    "score": round(score, 5),
                    "vector_rank": vector_rank.get(chunk_id),
                    "keyword_rank": keyword_rank.get(chunk_id),
                    "similarity": round(similarity[chunk_id], 3)
                    if chunk_id in similarity
                    else None,
                    "kept": pos <= top_k,
                    **describe(chunk_id),
                }
                for pos, (chunk_id, score) in enumerate(fused_shown, start=1)
            ],
        },
    }
