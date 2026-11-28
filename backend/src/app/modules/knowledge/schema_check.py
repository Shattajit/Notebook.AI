"""Fail fast when the configured embedding dimension disagrees with the database column."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


class EmbeddingSchemaMismatchError(RuntimeError):
    pass


async def assert_vector_dimension(engine: AsyncEngine, expected: int) -> None:
    async with engine.connect() as conn:
        exists = await conn.scalar(text("SELECT to_regclass('document_chunks')"))
        if exists is None:
            return  # migrations not applied yet; nothing to compare
        actual = await conn.scalar(
            text(
                "SELECT atttypmod FROM pg_attribute "
                "WHERE attrelid = 'document_chunks'::regclass AND attname = 'embedding'"
            )
        )
    if actual is not None and actual != expected:
        raise EmbeddingSchemaMismatchError(
            f"EMBEDDING_DIMENSIONS={expected} but the database column is vector({actual}). "
            "Changing the embedding model's dimensions requires a migration and re-indexing "
            "all documents."
        )
