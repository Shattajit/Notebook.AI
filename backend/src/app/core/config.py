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

    # --- auth / sessions ---
    session_ttl_hours: int = 168
    session_cookie_name: str = "nb_session"
    csrf_cookie_name: str = "nb_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    password_min_length: int = 8
    password_max_length: int = 128
    auth_rate_limit_attempts: int = 10
    auth_rate_limit_window_seconds: int = 60
    # Only enable when the API is reachable exclusively through a trusted reverse proxy;
    # otherwise clients could spoof X-Forwarded-For to dodge the rate limit.
    trust_forwarded_for: bool = False

    # --- uploads / storage ---
    storage_path: Path = Path("./storage")
    max_upload_bytes: int = 10 * 1024 * 1024
    max_uncompressed_bytes: int = 100 * 1024 * 1024
    allowed_extensions: list[str] = Field(default_factory=lambda: ["pdf", "docx", "txt", "md"])
    max_pdf_pages: int = 500

    # --- ingestion ---
    chunk_max_tokens: int = 300
    chunk_overlap_tokens: int = 40
    embedding_batch_size: int = 16
    worker_poll_seconds: float = 2.0
    job_max_attempts: int = 3
    job_retry_backoff_seconds: int = 15
    job_lock_timeout_seconds: int = 600

    # --- embeddings (model + dimension must match the DB vector column) ---
    embedding_provider: str = "sentence_transformers"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimensions: int = 384
    embedding_query_prefix: str = "Represent this sentence for searching relevant passages: "

    # --- retrieval ---
    retrieval_top_k: int = 5
    retrieval_candidates: int = 20
    retrieval_rrf_k: int = 60
    # Calibrated for bge-small-en-v1.5 (scripts/measure_similarity.py): unrelated ~0.32-0.43,
    # generic "summarize" prompts ~0.45-0.47, specific on-topic questions ~0.7-0.9.
    retrieval_min_similarity: float = 0.40
    context_max_tokens: int = 2200

    # --- LLM ---
    llm_provider: str = "ollama"
    llm_model: str = "llama3.2:3b"
    ollama_base_url: str = "http://localhost:11434"
    llm_num_ctx: int = 4096
    llm_temperature: float = 0.2
    llm_timeout_seconds: float = 300.0
    llm_keep_alive: str = "10m"

    # --- pipeline inspector (teaching/debug view; off by default) ---
    # When true the worker records what each ingestion stage did and the answer stream carries
    # `trace` events. Nothing is recorded or emitted when false.
    pipeline_inspector_enabled: bool = False
    inspector_max_chunks: int = 40  # chunks kept in an ingestion trace
    inspector_vector_preview: int = 12  # leading numbers of an embedding shown to the user
    inspector_list_size: int = 8  # rows kept per ranking in a retrieval trace

    # --- conversations ---
    history_messages: int = 6
    max_question_chars: int = 2000
    insufficient_answer: str = (
        "I couldn't find enough information about that in the sources in this notebook."
    )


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
