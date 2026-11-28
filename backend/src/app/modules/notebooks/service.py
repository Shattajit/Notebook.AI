from __future__ import annotations

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notebooks.models import Notebook
from app.shared.kernel.errors import NotFoundError


def _like_escape(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def get_owned(session: AsyncSession, notebook_id: uuid.UUID, user_id: uuid.UUID) -> Notebook:
    """Ownership is always enforced here. Other users' notebooks look like they don't exist."""
    notebook = await session.scalar(
        select(Notebook).where(Notebook.id == notebook_id, Notebook.user_id == user_id)
    )
    if notebook is None:
        raise NotFoundError("Notebook not found")
    return notebook


async def list_notebooks(
    session: AsyncSession, user_id: uuid.UUID, query: str | None = None
) -> list[Notebook]:
    stmt = select(Notebook).where(Notebook.user_id == user_id)
    if query and query.strip():
        pattern = f"%{_like_escape(query.strip())}%"
        stmt = stmt.where(Notebook.title.ilike(pattern, escape="\\"))
    return list((await session.scalars(stmt.order_by(Notebook.updated_at.desc()))).all())


async def create_notebook(
    session: AsyncSession, user_id: uuid.UUID, title: str, description: str | None
) -> Notebook:
    notebook = Notebook(user_id=user_id, title=title, description=description)
    session.add(notebook)
    await session.commit()
    return notebook


async def update_notebook(
    session: AsyncSession,
    notebook: Notebook,
    title: str | None,
    description: str | None,
    description_provided: bool,
) -> Notebook:
    if title is not None:
        notebook.title = title
    if description_provided:
        notebook.description = description
    await session.commit()
    return notebook


async def touch(session: AsyncSession, notebook: Notebook) -> None:
    """Bump updated_at so 'recent notebooks' reflects activity."""
    await session.execute(
        update(Notebook)
        .where(Notebook.id == notebook.id)
        .values(updated_at=func.now())
        .execution_options(synchronize_session=False)
    )
