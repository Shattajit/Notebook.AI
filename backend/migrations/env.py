"""Alembic environment. The DB URL comes from app config + secrets, never from alembic.ini."""

import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import database_url, get_settings, load_secrets
from app.shared.infrastructure.database import Base
from app.shared.infrastructure.registry import import_all_models

import_all_models()

target_metadata = Base.metadata


def _url():
    settings = get_settings()
    return database_url(settings, load_secrets(settings))


def run_migrations_offline() -> None:
    context.configure(
        url=_url().render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(_url())
    async with engine.connect() as connection:
        await connection.run_sync(_do_run)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
