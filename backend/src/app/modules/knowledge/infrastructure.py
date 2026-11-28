"""Embedding provider implementations and the provider factory."""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any

from app.core.config import Settings
from app.modules.knowledge.domain.ports import EmbeddingError, EmbeddingProvider

logger = logging.getLogger(__name__)


class SentenceTransformerProvider:
    """Local embeddings via Sentence Transformers. The model loads lazily, once per process."""

    def __init__(self, model_name: str, dimensions: int, query_prefix: str, batch_size: int):
        self._model_name = model_name
        self._dimensions = dimensions
        self._query_prefix = query_prefix
        self._batch_size = batch_size
        self._model: Any = None
        self._lock = threading.Lock()

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def _load(self) -> Any:
        with self._lock:
            if self._model is None:
                try:
                    from sentence_transformers import SentenceTransformer
                except ImportError as exc:
                    raise EmbeddingError(
                        "sentence-transformers is not installed (install the 'ml' extra)"
                    ) from exc
                logger.info("loading embedding model", extra={"model": self._model_name})
                self._model = SentenceTransformer(self._model_name, device="cpu")
                actual = self._model.get_sentence_embedding_dimension()
                if actual != self._dimensions:
                    self._model = None
                    raise EmbeddingError(
                        f"Model '{self._model_name}' produces {actual}-dimensional vectors but "
                        f"EMBEDDING_DIMENSIONS={self._dimensions}. Changing dimensions needs a "
                        "migration and re-indexing."
                    )
            return self._model

    def _encode(self, texts: list[str]) -> list[list[float]]:
        try:
            model = self._load()
            vectors = model.encode(
                texts,
                batch_size=self._batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        except EmbeddingError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingError("Embedding inference failed") from exc
        return [[float(x) for x in row] for row in vectors]

    def preload(self) -> None:
        self._load()

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await asyncio.to_thread(self._encode, texts)

    async def embed_query(self, text: str) -> list[float]:
        vectors = await asyncio.to_thread(self._encode, [self._query_prefix + text])
        return vectors[0]


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "sentence_transformers":
        return SentenceTransformerProvider(
            settings.embedding_model,
            settings.embedding_dimensions,
            settings.embedding_query_prefix,
            settings.embedding_batch_size,
        )
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider}")


def validate_vectors(vectors: list[list[float]], expected: int, count: int) -> None:
    if len(vectors) != count:
        raise EmbeddingError("Embedding provider returned the wrong number of vectors")
    for vector in vectors:
        if len(vector) != expected:
            raise EmbeddingError(
                f"Embedding has {len(vector)} dimensions; the database expects {expected}"
            )
