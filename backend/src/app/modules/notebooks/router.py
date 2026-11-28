from __future__ import annotations

import uuid

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import select

from app.modules.identity.dependencies import CurrentUser
from app.modules.notebooks import service
from app.modules.notebooks.schemas import NotebookCreate, NotebookOut, NotebookUpdate
from app.modules.sources import service as sources
from app.modules.sources.models import Document
from app.shared.infrastructure.deps import SessionDep

router = APIRouter(prefix="/notebooks", tags=["notebooks"])


async def _out(session, notebook, count: int | None = None) -> NotebookOut:  # noqa: ANN001
    if count is None:
        count = (await sources.count_by_notebook(session, [notebook.id])).get(notebook.id, 0)
    out = NotebookOut.model_validate(notebook)
    out.source_count = count
    return out


@router.post("", response_model=NotebookOut, status_code=status.HTTP_201_CREATED)
async def create_notebook(body: NotebookCreate, user: CurrentUser, session: SessionDep):
    notebook = await service.create_notebook(session, user.id, body.title, body.description)
    return await _out(session, notebook, 0)


@router.get("", response_model=list[NotebookOut])
async def list_notebooks(user: CurrentUser, session: SessionDep, q: str | None = None):
    items = await service.list_notebooks(session, user.id, q)
    counts = await sources.count_by_notebook(session, [n.id for n in items])
    return [await _out(session, n, counts.get(n.id, 0)) for n in items]


@router.get("/{notebook_id}", response_model=NotebookOut)
async def get_notebook(notebook_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return await _out(session, await service.get_owned(session, notebook_id, user.id))


@router.patch("/{notebook_id}", response_model=NotebookOut)
async def update_notebook(
    notebook_id: uuid.UUID, body: NotebookUpdate, user: CurrentUser, session: SessionDep
):
    notebook = await service.get_owned(session, notebook_id, user.id)
    updated = await service.update_notebook(
        session,
        notebook,
        body.title,
        body.description,
        "description" in body.model_fields_set,
    )
    return await _out(session, updated)


@router.delete("/{notebook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notebook(
    notebook_id: uuid.UUID, request: Request, user: CurrentUser, session: SessionDep
) -> Response:
    notebook = await service.get_owned(session, notebook_id, user.id)
    keys = list(
        (
            await session.scalars(
                select(Document.storage_key).where(Document.notebook_id == notebook.id)
            )
        ).all()
    )
    await session.delete(notebook)  # DB cascades documents, chunks, conversations, citations
    await session.commit()
    storage = request.app.state.storage
    for key in keys:
        await storage.delete(key)
    await storage.delete_prefix(str(notebook_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
