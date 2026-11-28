from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, File, Request, Response, UploadFile, status

from app.modules.identity.dependencies import CurrentUser
from app.modules.notebooks import service as notebooks
from app.modules.sources import service
from app.modules.sources.schemas import (
    DocumentOut,
    DocumentPreview,
    DocumentStatusOut,
    PreviewChunk,
)
from app.shared.infrastructure.deps import SessionDep, SettingsDep
from app.shared.kernel.errors import NotFoundError, PayloadTooLargeError

router = APIRouter(tags=["sources"])

_READ_BLOCK = 64 * 1024


async def _read_limited(file: UploadFile, limit: int) -> bytes:
    """Read an upload without ever buffering more than limit + 1 bytes."""
    buffer = bytearray()
    while block := await file.read(_READ_BLOCK):
        buffer.extend(block)
        if len(buffer) > limit:
            raise PayloadTooLargeError(f"File exceeds the {limit // (1024 * 1024)} MB limit")
    return bytes(buffer)


@router.post(
    "/notebooks/{notebook_id}/sources",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_source(
    notebook_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    settings: SettingsDep,
    file: UploadFile = File(...),
):
    notebook = await notebooks.get_owned(session, notebook_id, user.id)
    data = await _read_limited(file, settings.max_upload_bytes)
    return await service.upload_document(
        session, request.app.state.storage, settings, notebook, file.filename or "document", data
    )


@router.get("/notebooks/{notebook_id}/sources", response_model=list[DocumentOut])
async def list_sources(notebook_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    await notebooks.get_owned(session, notebook_id, user.id)
    return await service.list_documents(session, notebook_id)


@router.get("/sources/{source_id}", response_model=DocumentOut)
async def get_source(source_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return await service.get_owned_document(session, source_id, user.id)


@router.get("/sources/{source_id}/status", response_model=DocumentStatusOut)
async def get_source_status(source_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    document = await service.get_owned_document(session, source_id, user.id)
    return DocumentStatusOut(
        id=document.id,
        processing_status=document.processing_status,
        processing_error=document.processing_error,
        attempts=await service.job_attempts(session, document.id),
    )


@router.get("/sources/{source_id}/trace")
async def get_source_trace(
    source_id: uuid.UUID, user: CurrentUser, session: SessionDep, settings: SettingsDep
) -> dict[str, Any]:
    """What ingestion actually did to this file (pipeline inspector; 404 when disabled)."""
    document = await service.get_owned_document(session, source_id, user.id)
    if not settings.pipeline_inspector_enabled or document.processing_trace is None:
        raise NotFoundError("No processing trace is available for this source")
    return document.processing_trace


@router.post("/sources/{source_id}/retry", response_model=DocumentOut)
async def retry_source(
    source_id: uuid.UUID, user: CurrentUser, session: SessionDep, settings: SettingsDep
):
    document = await service.get_owned_document(session, source_id, user.id)
    await service.retry_document(session, settings, document)
    return document


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(
    source_id: uuid.UUID, request: Request, user: CurrentUser, session: SessionDep
) -> Response:
    document = await service.get_owned_document(session, source_id, user.id)
    await service.delete_document(session, request.app.state.storage, document)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/sources/{source_id}/preview", response_model=DocumentPreview)
async def preview_source(source_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    document = await service.get_owned_document(session, source_id, user.id)
    chunks = await service.preview_chunks(session, document)
    return DocumentPreview(
        document=DocumentOut.model_validate(document),
        chunks=[
            PreviewChunk(
                id=c.id,
                chunk_index=c.chunk_index,
                page_number=c.page_number,
                section_title=c.section_title,
                content=c.content,
            )
            for c in chunks
        ],
    )


@router.get("/sources/{source_id}/file")
async def download_source(
    source_id: uuid.UUID, request: Request, user: CurrentUser, session: SessionDep
) -> Response:
    """Original file. Only PDFs are shown inline; everything is served with nosniff."""
    document = await service.get_owned_document(session, source_id, user.id)
    data = await request.app.state.storage.read(document.storage_key)
    inline = document.mime_type == "application/pdf"
    disposition = "inline" if inline else "attachment"
    return Response(
        content=data,
        media_type=document.mime_type,
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(document.filename)}",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )
