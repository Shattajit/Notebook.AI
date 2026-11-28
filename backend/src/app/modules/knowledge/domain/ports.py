"""Knowledge-module abstractions. Domain code depends on these, never on concrete models."""

from __future__ import annotations

from typing import Protocol


class EmbeddingError(Exception):
    """Embedding inference failed or returned unusable vectors."""


class EmbeddingProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    @property
    def dimensions(self) -> int: ...

    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...
