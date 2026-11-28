"""LLM provider implementations (local Ollama) and factory."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator

import httpx

from app.core.config import Settings
from app.modules.conversations.domain.ports import ChatMessage, LLMError, LLMProvider

logger = logging.getLogger(__name__)


class OllamaProvider:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        num_ctx: int,
        temperature: float,
        timeout_seconds: float,
        keep_alive: str,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._options = {"num_ctx": num_ctx, "temperature": temperature}
        self._timeout = httpx.Timeout(timeout_seconds, connect=5.0)
        self._keep_alive = keep_alive

    @property
    def model_name(self) -> str:
        return self._model

    async def stream_chat(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": True,
            "options": self._options,
            "keep_alive": self._keep_alive,
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                async with client.stream(
                    "POST", f"{self._base_url}/api/chat", json=payload
                ) as response:
                    if response.status_code == 404:
                        raise LLMError(
                            f"The language model '{self._model}' is not installed in Ollama. "
                            f"Pull it with: ollama pull {self._model}"
                        )
                    if response.status_code >= 400:
                        logger.error("ollama error", extra={"status": response.status_code})
                        raise LLMError("The language model returned an error")
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if data.get("error"):
                            logger.error("ollama stream error", extra={"detail": data["error"]})
                            raise LLMError("The language model returned an error")
                        piece = (data.get("message") or {}).get("content")
                        if piece:
                            yield piece
                        if data.get("done"):
                            return
        except httpx.ConnectError as exc:
            raise LLMError(
                "The local language model is not reachable. Make sure Ollama is running."
            ) from exc
        except httpx.TimeoutException as exc:
            raise LLMError("The language model took too long to respond") from exc
        except httpx.HTTPError as exc:
            raise LLMError("The language model request failed") from exc


def build_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "ollama":
        return OllamaProvider(
            settings.ollama_base_url,
            settings.llm_model,
            num_ctx=settings.llm_num_ctx,
            temperature=settings.llm_temperature,
            timeout_seconds=settings.llm_timeout_seconds,
            keep_alive=settings.llm_keep_alive,
        )
    raise ValueError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")
