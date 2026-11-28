from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol, TypedDict


class ChatMessage(TypedDict):
    role: str  # system | user | assistant
    content: str


class LLMError(Exception):
    """The language model is unavailable or returned an unusable response (message is user-safe)."""


class LLMProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    def stream_chat(self, messages: list[ChatMessage]) -> AsyncIterator[str]: ...
