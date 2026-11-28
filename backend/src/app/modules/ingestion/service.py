"""Ingestion use cases: enqueue, claim, and process documents into embedded chunks."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.ingestion.domain.chunking import ChunkingConfig, chunk_blocks
from app.modules.ingestion.domain.extraction import ExtractionError, extract
from app.modules.ingestion.domain.trace import build_ingestion_trace
from app.modules.ingestion.models import JobStatus, ProcessingJob
from app.modules.knowledge.domain.ports import EmbeddingError, EmbeddingProvider
from app.modules.knowledge.infrastructure import validate_vectors
from app.modules.knowledge.models import DocumentChunk
from app.modules.sources.models import Document, DocumentStatus
from app.shared.infrastructure.storage import LocalFileStorage

logger = logging.getLogger(__name__)

GENERIC_FAILURE = "Processing failed unexpectedly. You can retry."


@dataclass(frozen=True)
class ClaimedJob:
    job_id: uuid.UUID
    document_id: uuid.UUID
    attempts: int
    max_attempts: int


async def enqueue(session: AsyncSession, document: Document, max_attempts: int) -> None:
    """Create (or reset) the job for a document and mark it QUEUED. Caller commits."""
    job = await session.scalar(
        select(ProcessingJob).where(ProcessingJob.document_id == document.id).with_for_update()
    )
    if job is None:
        session.add(ProcessingJob(document_id=document.id, max_attempts=max_attempts))
    else:
        job.status = JobStatus.QUEUED.value
        job.attempts = 0
        job.max_attempts = max_attempts
        job.available_at = datetime.now(UTC)
        job.locked_at = None
        job.locked_by = None
        job.last_error = None
    document.processing_status = DocumentStatus.QUEUED.value
    document.processing_error = None
    document.processing_trace = None


_CLAIM_SQL = text(
    """
    UPDATE processing_jobs
       SET status = 'processing', locked_at = now(), locked_by = :worker,
           attempts = attempts + 1, updated_at = now()
     WHERE id = (
        SELECT id FROM processing_jobs
         WHERE (status = 'queued' AND available_at <= now())
            OR (status = 'processing' AND locked_at < now() - make_interval(secs => :timeout))
         ORDER BY available_at
         LIMIT 1
         FOR UPDATE SKIP LOCKED
     )
    RETURNING id, document_id, attempts, max_attempts
    """
)


async def claim_next(
    session: AsyncSession, worker_id: str, lock_timeout_seconds: int
) -> ClaimedJob | None:
    row = (
        await session.execute(
            _CLAIM_SQL, {"worker": worker_id, "timeout": float(lock_timeout_seconds)}
        )
    ).first()
    await session.commit()
    if row is None:
        return None
    return ClaimedJob(row.id, row.document_id, row.attempts, row.max_attempts)


async def _finish_failed(
    factory: async_sessionmaker[AsyncSession],
    job: ClaimedJob,
    message: str,
    *,
    retry: bool,
    backoff_seconds: int,
    internal_error: str,
) -> None:
    async with factory() as session:
        db_job = await session.get(ProcessingJob, job.job_id)
        document = await session.get(Document, job.document_id)
        if db_job is None:
            return
        db_job.last_error = internal_error[:2000]
        db_job.locked_at = None
        db_job.locked_by = None
        if retry and job.attempts < job.max_attempts:
            db_job.status = JobStatus.QUEUED.value
            db_job.available_at = datetime.now(UTC) + timedelta(seconds=backoff_seconds)
            if document is not None:
                document.processing_status = DocumentStatus.QUEUED.value
        else:
            db_job.status = JobStatus.FAILED.value
            if document is not None:
                document.processing_status = DocumentStatus.FAILED.value
                document.processing_error = message
        await session.commit()


async def process_job(
    factory: async_sessionmaker[AsyncSession],
    storage: LocalFileStorage,
    embedder: EmbeddingProvider,
    settings: Settings,
    job: ClaimedJob,
) -> None:
    log = {"job_id": str(job.job_id), "document_id": str(job.document_id)}
    try:
        async with factory() as session:
            document = await session.get(Document, job.document_id)
            if document is None:
                logger.info("document vanished before processing", extra=log)
                return
            document.processing_status = DocumentStatus.PROCESSING.value
            storage_key, extension = document.storage_key, document.filename.rsplit(".", 1)[-1]
            notebook_id = document.notebook_id
            await session.commit()

        timings: dict[str, int] = {}
        mark = time.perf_counter()

        def lap(name: str) -> None:
            nonlocal mark
            now = time.perf_counter()
            timings[name] = round((now - mark) * 1000)
            mark = now

        data = await storage.read(storage_key)
        extracted = await asyncio.to_thread(
            extract, data, extension.lower(), max_pdf_pages=settings.max_pdf_pages
        )
        lap("extract")
        chunk_config = ChunkingConfig(settings.chunk_max_tokens, settings.chunk_overlap_tokens)
        chunks = chunk_blocks(extracted.blocks, chunk_config)
        lap("chunk")
        if not chunks:
            raise ExtractionError("The document contains no text")

        vectors: list[list[float]] = []
        for start in range(0, len(chunks), settings.embedding_batch_size):
            batch = [c.content for c in chunks[start : start + settings.embedding_batch_size]]
            vectors.extend(await embedder.embed_documents(batch))
        validate_vectors(vectors, settings.embedding_dimensions, len(chunks))
        lap("embed")

        async with factory() as session:
            document = await session.get(Document, job.document_id)
            db_job = await session.get(ProcessingJob, job.job_id)
            if document is None or db_job is None:
                return
            # Single transaction: old chunks out, new chunks in, status flipped together, so
            # partial data is never visible and reprocessing never duplicates chunks.
            await session.execute(
                delete(DocumentChunk).where(DocumentChunk.document_id == document.id)
            )
            session.add_all(
                DocumentChunk(
                    document_id=document.id,
                    notebook_id=notebook_id,
                    chunk_index=chunk.index,
                    content=chunk.content,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    token_count=chunk.token_count,
                    embedding=vector,
                    embedding_model=embedder.model_name,
                )
                for chunk, vector in zip(chunks, vectors, strict=True)
            )
            document.processing_status = DocumentStatus.COMPLETED.value
            document.processing_error = None
            document.page_count = extracted.page_count
            if settings.pipeline_inspector_enabled:
                lap("store")
                document.processing_trace = build_ingestion_trace(
                    page_count=extracted.page_count,
                    block_count=len(extracted.blocks),
                    characters=sum(len(b.text) for b in extracted.blocks),
                    chunks=chunks,
                    vectors=vectors,
                    chunking=chunk_config,
                    embedding_model=embedder.model_name,
                    embedding_dimensions=settings.embedding_dimensions,
                    batch_size=settings.embedding_batch_size,
                    timings_ms=timings,
                    max_chunks=settings.inspector_max_chunks,
                    preview_size=settings.inspector_vector_preview,
                )
            db_job.status = JobStatus.COMPLETED.value
            db_job.locked_at = None
            db_job.locked_by = None
            db_job.last_error = None
            await session.commit()
        logger.info("document processed", extra={**log, "chunks": len(chunks)})
    except ExtractionError as exc:
        logger.warning("extraction failed", extra={**log, "reason": str(exc)})
        await _finish_failed(
            factory, job, str(exc), retry=False, backoff_seconds=0, internal_error=str(exc)
        )
    except (EmbeddingError, Exception) as exc:  # noqa: BLE001
        logger.error("processing failed", extra=log, exc_info=exc)
        await _finish_failed(
            factory,
            job,
            GENERIC_FAILURE,
            retry=True,
            backoff_seconds=settings.job_retry_backoff_seconds * job.attempts,
            internal_error=f"{type(exc).__name__}: {exc}",
        )


async def run_one(
    factory: async_sessionmaker[AsyncSession],
    storage: LocalFileStorage,
    embedder: EmbeddingProvider,
    settings: Settings,
    worker_id: str,
) -> bool:
    """Claim and process a single job. Returns False when the queue is empty."""
    async with factory() as session:
        job = await claim_next(session, worker_id, settings.job_lock_timeout_seconds)
    if job is None:
        return False
    if job.attempts > job.max_attempts:
        await _finish_failed(
            factory,
            job,
            GENERIC_FAILURE,
            retry=False,
            backoff_seconds=0,
            internal_error="Exceeded maximum attempts",
        )
        return True
    await process_job(factory, storage, embedder, settings, job)
    return True
