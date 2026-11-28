from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.bootstrap.app_factory import create_app
from app.core.config import Secrets, Settings


def pytest_collection_modifyitems(items):
    for item in items:
        parts = Path(str(item.fspath)).parts
        if "integration" in parts or "eval" in parts:
            item.add_marker(pytest.mark.integration)


@pytest.fixture
def settings() -> Settings:
    return Settings(environment="test", db_host="127.0.0.1", db_port=1, secrets_file=None)


@pytest.fixture
def secrets() -> Secrets:
    return Secrets(db_password=SecretStr("test-password"), session_secret=SecretStr("test-secret"))


@pytest.fixture
async def client(settings: Settings, secrets: Secrets):
    app = create_app(settings, secrets)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            yield c
