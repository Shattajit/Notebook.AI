"""Payloads for the pipeline inspector's `trace` events. Pure: they only describe data the
answer pipeline already produced, so what the user sees is what actually happened."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from app.modules.conversations.domain.citations import ResolvedAnswer, select_quote
from app.modules.conversations.domain.ports import ChatMessage
from app.modules.conversations.domain.prompt import (
    REDACTION,
    ContextSource,
    prepare_source_text,
)
from app.modules.ingestion.domain.chunking import count_tokens
from app.modules.knowledge.domain.ranking import keyword_terms

_MARKER_NUMBERS = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def embed_question_trace(
    vector: Sequence[float], *, model: str, ms: int, preview_size: int
) -> dict[str, Any]:
    return {
        "stage": "embed_question",
        "model": model,
        "dimensions": len(vector),
        "preview": [round(float(v), 3) for v in vector[:preview_size]],
        "ms": ms,
    }


def threshold_trace(best_similarity: float, minimum: float) -> dict[str, Any]:
    return {
        "stage": "threshold",
        "best_similarity": round(best_similarity, 3),
        "minimum": minimum,
        "passed": best_similarity >= minimum,
    }


def prompt_trace(
    messages: Sequence[ChatMessage],
    sources: Sequence[ContextSource],
    *,
    history_count: int,
    context_max_tokens: int,
    num_ctx: int,
    model: str,
) -> dict[str, Any]:
    shown = []
    for source in sources:
        text = prepare_source_text(source.chunk.content)
        shown.append(
            {
                "number": source.number,
                "document": source.chunk.document_name,
                "page": source.chunk.page_number,
                "text": text,
                "removed_instructions": REDACTION in text,
                "tokens": count_tokens(source.chunk.content),
            }
        )
    return {
        "stage": "prompt",
        "model": model,
        "system": messages[0]["content"],
        "history_count": history_count,
        "sources": shown,
        "user_message": messages[-1]["content"],
        "source_tokens": sum(s["tokens"] for s in shown),
        "context_max_tokens": context_max_tokens,
        "num_ctx": num_ctx,
    }


def citations_trace(
    raw: str, resolved: ResolvedAnswer, sources: Sequence[ContextSource]
) -> dict[str, Any]:
    """Which [n] the model wrote, which survived verification, and the quote chosen for each."""
    written: list[int] = []
    for match in _MARKER_NUMBERS.finditer(raw):
        for number in (int(x) for x in re.split(r"\s*,\s*", match.group(1))):
            if number not in written:
                written.append(number)
    valid = {s.number for s in sources}
    by_number = {s.number: s.chunk for s in sources}
    links = []
    for number in resolved.numbers:
        chunk = by_number[number]
        sentence = resolved.sentences.get(number, "")
        quote = select_quote(chunk.content, sentence)
        links.append(
            {
                "number": number,
                "document": chunk.document_name,
                "page": chunk.page_number,
                "answer_sentence": sentence,
                "quote": quote,
                "shared_terms": sorted(
                    set(keyword_terms(sentence, limit=50)) & set(keyword_terms(quote, limit=200))
                ),
            }
        )
    return {
        "stage": "citations",
        "written": written,
        "removed": [n for n in written if n not in valid],
        "links": links,
    }
