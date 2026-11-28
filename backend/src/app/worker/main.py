"""Background worker process: claims ingestion jobs and processes them."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import socket

from app.core.config import database_url, get_settings, load_secrets
from app.core.logging import configure_logging
from app.modules.ingestion.service import run_one
from app.modules.knowledge.infrastructure import (
    SentenceTransformerProvider,
    build_embedding_provider,
)
from app.modules.knowledge.schema_check import assert_vector_dimension
from app.shared.infrastructure.database import create_engine, create_session_factory
from app.shared.infrastructure.registry import import_all_models
from app.shared.infrastructure.storage import LocalFileStorage

logger = logging.getLogger("worker")


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    import_all_models()
    secrets = load_secrets(settings)
    engine = create_engine(database_url(settings, secrets))
    await assert_vector_dimension(engine, settings.embedding_dimensions)
    factory = create_session_factory(engine)
    storage = LocalFileStorage(settings.storage_path)
    embedder = build_embedding_provider(settings)
    if isinstance(embedder, SentenceTransformerProvider):
        await asyncio.to_thread(embedder.preload)  # fail at startup, not on the first job

    worker_id = f"{socket.gethostname()}-{os.getpid()}"
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows event loops
            signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop.set))

    logger.info("worker started", extra={"worker_id": worker_id})
    while not stop.is_set():
        try:
            worked = await run_one(factory, storage, embedder, settings, worker_id)
        except Exception:  # noqa: BLE001 - the loop must survive transient DB errors
            logger.exception("worker iteration failed")
            worked = False
        if not worked:
            try:
                await asyncio.wait_for(stop.wait(), timeout=settings.worker_poll_seconds)
            except TimeoutError:
                pass
    await engine.dispose()
    logger.info("worker stopped")


if __name__ == "__main__":
    asyncio.run(main())
