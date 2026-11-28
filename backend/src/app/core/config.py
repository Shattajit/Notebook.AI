"""Typed application configuration.

Non-secret settings come from environment variables (see ``.env.example``).
Secrets come from environment variables or, locally, from a JSON file outside the
repo whose path is given by ``SECRETS_FILE``. Environment variables win.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class MissingSecretError(RuntimeError):
    """Raised at startup when a required secret is not provided."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    app_name: str = "Notebook.AI"
    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(default_factory=list)

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "notebook_ai"
    db_user: str = "notebook_ai"

    secrets_file: Path | None = None


class Secrets(BaseModel):
    db_password: SecretStr
    session_secret: SecretStr


REQUIRED_SECRETS: tuple[str, ...] = ("db_password", "session_secret")


def _read_secrets_file(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    if not path.is_file():
        raise MissingSecretError(f"SECRETS_FILE points to a missing file: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise MissingSecretError("SECRETS_FILE must contain a JSON object")
    return {str(k).lower(): str(v) for k, v in data.items()}


def load_secrets(settings: Settings, env: dict[str, str] | None = None) -> Secrets:
    """Merge file secrets with environment variables (environment wins)."""
    import os

    environ = {k.lower(): v for k, v in (env if env is not None else os.environ).items()}
    values = _read_secrets_file(settings.secrets_file)
    for name in REQUIRED_SECRETS:
        if name in environ:
            values[name] = environ[name]
    missing = [name for name in REQUIRED_SECRETS if not values.get(name)]
    if missing:
        raise MissingSecretError(
            "Missing required secrets: "
            + ", ".join(missing)
            + ". Provide them as environment variables or in the JSON file at SECRETS_FILE."
        )
    return Secrets(**{name: values[name] for name in REQUIRED_SECRETS})


def database_url(settings: Settings, secrets: Secrets) -> URL:
    return URL.create(
        "postgresql+asyncpg",
        username=settings.db_user,
        password=secrets.db_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
