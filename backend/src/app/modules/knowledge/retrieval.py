"""Hybrid retrieval: pgvector similarity + PostgreSQL full-text search fused with RRF.

Every query is filtered by notebook_id and only reads COMPLETED documents, so partially
processed or foreign data can never be retrieved.
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.domain.ranking import reciprocal_rank_fusion, to_or_tsquery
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
) -> RetrievalResult:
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
        rankings.append([row.id for row in fts_rows])

    fused = reciprocal_rank_fusion(rankings, k=rrf_k)[:top_k]
    if not fused:
        return RetrievalResult([], 0.0)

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
    return RetrievalResult(chunks, best)
