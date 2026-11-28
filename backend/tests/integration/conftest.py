"""Integration fixtures: a real PostgreSQL (pgvector) database, migrated with Alembic.

Requires the compose `db` service (or any PostgreSQL with pgvector) and SECRETS_FILE set.
A dedicated database (`notebook_ai_test`) is created so development data is never touched.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.bootstrap.app_factory import create_app
from app.core.config import Settings, database_url, load_secrets
from tests.fakes import EchoLLM, HashEmbedder

TEST_DB = "notebook_ai_test"
BACKEND_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def base_settings() -> Settings:
    return Settings(db_name=TEST_DB, environment="test")


@pytest.fixture(scope="session")
def _database(base_settings: Settings):
    """Create the test database once and migrate it to head (this also tests the migrations)."""
    import asyncio

    secrets = load_secrets(base_settings)
    admin_settings = base_settings.model_copy(update={"db_name": "postgres"})

    async def create() -> None:
        engine = create_async_engine(
            database_url(admin_settings, secrets), isolation_level="AUTOCOMMIT"
        )
        async with engine.connect() as conn:
            exists = await conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": TEST_DB}
            )
            if not exists:
                await conn.execute(text(f'CREATE DATABASE "{TEST_DB}"'))
        await engine.dispose()

    asyncio.run(create())
    env = {**os.environ, "DB_NAME": TEST_DB}
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        env=env,
        check=True,
        capture_output=True,
    )
    return True


@pytest.fixture
async def clean_db(_database, base_settings: Settings):
    secrets = load_secrets(base_settings)
    engine = create_async_engine(database_url(base_settings, secrets))
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE users, user_sessions, notebooks, documents, processing_jobs, "
                "document_chunks, conversations, messages, citations RESTART IDENTITY CASCADE"
            )
        )
    yield engine
    await engine.dispose()


@pytest.fixture
def settings(base_settings: Settings, tmp_path: Path) -> Settings:
    return base_settings.model_copy(
        update={
            "storage_path": tmp_path / "storage",
            "auth_rate_limit_attempts": 1000,
            "retrieval_min_similarity": 0.2,
            "job_retry_backoff_seconds": 0,
        }
    )


@pytest.fixture
def embedder() -> HashEmbedder:
    return HashEmbedder()


@pytest.fixture
def llm() -> EchoLLM:
    return EchoLLM()


@pytest.fixture
async def app(clean_db, settings, embedder, llm):
    application = create_app(settings, load_secrets(settings), embedder=embedder, llm=llm)
    async with application.router.lifespan_context(application):
        yield application


async def make_client(app) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")


async def register(
    client: AsyncClient, email: str, password: str = "correct horse battery"
) -> dict:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    client.headers["X-CSRF-Token"] = client.cookies.get("nb_csrf")
    return response.json()


@pytest.fixture
async def client(app):
    async with await make_client(app) as c:
        await register(c, "alice@example.com")
        yield c


@pytest.fixture
async def other_client(app):
    """A second, independent user (separate cookie jar)."""
    async with await make_client(app) as c:
        await register(c, "bob@example.com")
        yield c


@pytest.fixture
async def notebook(client) -> dict:
    response = await client.post("/api/v1/notebooks", json={"title": "Research"})
    assert response.status_code == 201
    return response.json()
