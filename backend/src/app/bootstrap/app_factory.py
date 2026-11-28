"""Application factory: wires config, logging, middleware, errors, providers and routers."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.middleware.correlation import CorrelationIdMiddleware
from app.api.v1 import health, public_config
from app.core.config import Secrets, Settings, database_url, get_settings, load_secrets
from app.core.logging import configure_logging, correlation_id_var
from app.modules.conversations import router as conversations_router
from app.modules.conversations.domain.ports import LLMProvider
from app.modules.conversations.infrastructure import build_llm_provider
from app.modules.conversations.service import fail_stale_streaming_messages
from app.modules.identity import router as identity_router
from app.modules.knowledge.domain.ports import EmbeddingProvider
from app.modules.knowledge.infrastructure import build_embedding_provider
from app.modules.knowledge.schema_check import assert_vector_dimension
from app.modules.notebooks import router as notebooks_router
from app.modules.sources import router as sources_router
from app.shared.infrastructure.database import create_engine, create_session_factory, ping
from app.shared.infrastructure.rate_limit import InMemoryRateLimiter
from app.shared.infrastructure.registry import import_all_models
from app.shared.infrastructure.storage import LocalFileStorage
from app.shared.kernel.errors import AppError

logger = logging.getLogger(__name__)


def _error(
    code: str,
    message: str,
    status_code: int,
    details: object | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    error: dict[str, object] = {
        "code": code,
        "message": message,
        "request_id": correlation_id_var.get(),
    }
    if details is not None:
        error["details"] = details
    return JSONResponse({"error": error}, status_code=status_code, headers=headers)


def create_app(
    settings: Settings | None = None,
    secrets: Secrets | None = None,
    *,
    embedder: EmbeddingProvider | None = None,
    llm: LLMProvider | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    import_all_models()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        resolved = secrets or load_secrets(settings)  # fails fast if a secret is missing
        engine = create_engine(database_url(settings, resolved))
        factory = create_session_factory(engine)
        app.state.engine = engine
        app.state.session_factory = factory
        app.state.secrets = resolved
        app.state.storage = LocalFileStorage(settings.storage_path)
        app.state.embedder = embedder or build_embedding_provider(settings)
        app.state.llm = llm or build_llm_provider(settings)
        app.state.auth_rate_limiter = InMemoryRateLimiter(
            settings.auth_rate_limit_attempts, settings.auth_rate_limit_window_seconds
        )
        if await ping(engine):
            await assert_vector_dimension(engine, settings.embedding_dimensions)
            try:
                interrupted = await fail_stale_streaming_messages(factory)
                if interrupted:
                    logger.warning("marked interrupted answers", extra={"count": interrupted})
            except Exception:  # noqa: BLE001 - tables may not exist before migrations
                logger.warning("skipped stale-message cleanup (schema not ready)")
        else:
            logger.warning("database not reachable at startup")
        logger.info("application started", extra={"environment": settings.environment})
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.state.settings = settings

    app.add_middleware(CorrelationIdMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        return _error(exc.code, exc.message, exc.status_code, exc.details, exc.headers)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return _error("http_error", str(exc.detail), exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()
        ]
        return _error("validation_error", "Request validation failed", 422, fields)

    @app.exception_handler(Exception)
    async def unhandled_error(_: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled error", exc_info=exc)
        return _error("internal_error", "An unexpected error occurred", 500)

    prefix = settings.api_prefix
    app.include_router(health.router, prefix=prefix)
    app.include_router(public_config.router, prefix=prefix)
    app.include_router(identity_router.router, prefix=prefix)
    app.include_router(notebooks_router.router, prefix=prefix)
    app.include_router(sources_router.router, prefix=prefix)
    app.include_router(conversations_router.router, prefix=prefix)
    return app
