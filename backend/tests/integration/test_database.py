"""Database-level checks: extension, schema constraints and the startup dimension guard."""

import pytest
from sqlalchemy import text

from app.core.config import load_secrets
from app.modules.knowledge.schema_check import (
    EmbeddingSchemaMismatchError,
    assert_vector_dimension,
)

API = "/api/v1"


async def test_pgvector_extension_is_installed(clean_db):
    async with clean_db.connect() as conn:
        assert await conn.scalar(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")) == 1


async def test_ready_endpoint_reports_database_up(client):
    response = await client.get(f"{API}/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up"}


async def test_expected_indexes_exist(clean_db):
    async with clean_db.connect() as conn:
        names = {
            r[0]
            for r in await conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'document_chunks'")
            )
        }
    assert {"ix_chunks_embedding_hnsw", "ix_chunks_content_tsv"} <= names


async def test_dimension_guard_passes_when_matching(clean_db):
    await assert_vector_dimension(clean_db, 384)


async def test_dimension_guard_fails_fast_on_mismatch(clean_db):
    with pytest.raises(EmbeddingSchemaMismatchError, match="re-index"):
        await assert_vector_dimension(clean_db, 768)


async def test_secrets_loader_reads_the_configured_file(base_settings):
    assert load_secrets(base_settings).db_password.get_secret_value()
