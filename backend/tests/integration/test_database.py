"""Needs a running PostgreSQL with pgvector (see docker-compose.yml)."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.bootstrap.app_factory import create_app
from app.core.config import Settings, database_url, load_secrets
from app.shared.infrastructure.database import create_engine

pytestmark = pytest.mark.integration


async def test_pgvector_extension_is_installed():
    settings = Settings()
    engine = create_engine(database_url(settings, load_secrets(settings)))
    try:
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'"))
            assert result.scalar() == 1
    finally:
        await engine.dispose()


async def test_ready_endpoint_reports_database_up():
    settings = Settings()
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as client:
            response = await client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up"}
