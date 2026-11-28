from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.ingestion import service as ingestion
from app.modules.ingestion.models import ProcessingJob
from app.modules.knowledge.models import DocumentChunk
from app.modules.notebooks import service as notebooks
from app.modules.notebooks.models import Notebook
from app.modules.sources.models import Document, DocumentStatus
from app.modules.sources.validation import validate_upload
from app.shared.infrastructure.storage import LocalFileStorage
from app.shared.kernel.errors import AppError, ConflictError, NotFoundError


async def get_owned_document(
    session: AsyncSession, document_id: uuid.UUID, user_id: uuid.UUID
) -> Document:
    document = await session.scalar(
        select(Document)
        .join(Notebook, Notebook.id == Document.notebook_id)
        .where(Document.id == document_id, Notebook.user_id == user_id)
    )
    if document is None:
        raise NotFoundError("Source not found")
    return document


async def list_documents(session: AsyncSession, notebook_id: uuid.UUID) -> list[Document]:
    return list(
        (
            await session.scalars(
                select(Document)
                .where(Document.notebook_id == notebook_id)
                .order_by(Document.created_at.desc())
            )
        ).all()
    )


async def count_by_notebook(
    session: AsyncSession, notebook_ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    if not notebook_ids:
        return {}
    rows = await session.execute(
        select(Document.notebook_id, func.count())
        .where(Document.notebook_id.in_(notebook_ids))
        .group_by(Document.notebook_id)
    )
    return {notebook_id: count for notebook_id, count in rows.all()}


async def upload_document(
    session: AsyncSession,
    storage: LocalFileStorage,
    settings: Settings,
    notebook: Notebook,
    original_filename: str,
    data: bytes,
) -> Document:
    validated = validate_upload(
        original_filename,
        data,
        allowed_extensions=settings.allowed_extensions,
        max_bytes=settings.max_upload_bytes,
        max_uncompressed_bytes=settings.max_uncompressed_bytes,
    )
    checksum = hashlib.sha256(data).hexdigest()
    existing = await session.scalar(
        select(Document.id).where(
            Document.notebook_id == notebook.id, Document.checksum == checksum
        )
    )
    if existing is not None:
        raise ConflictError("This file is already in the notebook", code="duplicate_source")

    storage_key = f"{notebook.id}/{uuid.uuid4().hex}.{validated.extension}"
    await storage.save(storage_key, data)
    document = Document(
        notebook_id=notebook.id,
        filename=validated.safe_filename,
        original_filename=original_filename[:255],
        mime_type=validated.mime_type,
        file_size=len(data),
        storage_key=storage_key,
        checksum=checksum,
        processing_status=DocumentStatus.UPLOADED.value,
    )
    session.add(document)
    try:
        await session.flush()
        await ingestion.enqueue(session, document, settings.job_max_attempts)
        await notebooks.touch(session, notebook)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        await storage.delete(storage_key)
        raise ConflictError(
            "This file is already in the notebook", code="duplicate_source"
        ) from exc
    except Exception:
        await session.rollback()
        await storage.delete(storage_key)
        raise
    return document


async def delete_document(
    session: AsyncSession, storage: LocalFileStorage, document: Document
) -> None:
    key = document.storage_key
    await session.delete(document)
    await session.commit()
    await storage.delete(key)


async def retry_document(session: AsyncSession, settings: Settings, document: Document) -> None:
    if document.processing_status != DocumentStatus.FAILED.value:
        raise AppError("Only failed sources can be retried", code="invalid_state", status_code=409)
    await ingestion.enqueue(session, document, settings.job_max_attempts)
    await session.commit()


async def job_attempts(session: AsyncSession, document_id: uuid.UUID) -> int:
    value = await session.scalar(
        select(ProcessingJob.attempts).where(ProcessingJob.document_id == document_id)
    )
    return value or 0


async def preview_chunks(session: AsyncSession, document: Document) -> list[DocumentChunk]:
    if document.processing_status != DocumentStatus.COMPLETED.value:
        raise AppError("This source has not finished processing", code="not_ready", status_code=409)
    return list(
        (
            await session.scalars(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == document.id)
                .order_by(DocumentChunk.chunk_index)
            )
        ).all()
    )
