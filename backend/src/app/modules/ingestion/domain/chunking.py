"""Document-aware chunking. Pure and independently testable (no I/O, no framework imports)."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

_TOKEN = re.compile(r"\w+|[^\w\s]", re.UNICODE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def count_tokens(text: str) -> int:
    """Cheap, deterministic token estimate (words and punctuation)."""
    return len(_TOKEN.findall(text))


@dataclass(frozen=True)
class Block:
    """A paragraph-level unit produced by extraction."""

    text: str
    page_number: int | None = None
    section_title: str | None = None


@dataclass(frozen=True)
class Chunk:
    index: int
    content: str
    page_number: int | None
    section_title: str | None
    token_count: int


@dataclass(frozen=True)
class ChunkingConfig:
    max_tokens: int
    overlap_tokens: int

    def __post_init__(self) -> None:
        if self.max_tokens < 10:
            raise ValueError("max_tokens must be at least 10")
        if not 0 <= self.overlap_tokens < self.max_tokens:
            raise ValueError("overlap_tokens must be >= 0 and < max_tokens")


def _split_long(text: str, max_tokens: int, counter: Callable[[str], int]) -> list[str]:
    """Split an oversized paragraph on sentence boundaries, then on words."""
    pieces: list[str] = []
    current: list[str] = []
    current_tokens = 0
    for sentence in _SENTENCE.split(text):
        tokens = counter(sentence)
        if tokens > max_tokens:
            if current:
                pieces.append(" ".join(current))
                current, current_tokens = [], 0
            words = sentence.split()
            window: list[str] = []
            window_tokens = 0
            for word in words:
                word_tokens = counter(word)
                if window and window_tokens + word_tokens > max_tokens:
                    pieces.append(" ".join(window))
                    window, window_tokens = [], 0
                window.append(word)
                window_tokens += word_tokens
            if window:
                pieces.append(" ".join(window))
            continue
        if current and current_tokens + tokens > max_tokens:
            pieces.append(" ".join(current))
            current, current_tokens = [], 0
        current.append(sentence)
        current_tokens += tokens
    if current:
        pieces.append(" ".join(current))
    return pieces


def _overlap_tail(text: str, overlap_tokens: int) -> str:
    if overlap_tokens <= 0:
        return ""
    words = text.split()
    return " ".join(words[-overlap_tokens:]) if len(words) > overlap_tokens else ""


def chunk_blocks(
    blocks: list[Block],
    config: ChunkingConfig,
    counter: Callable[[str], int] = count_tokens,
) -> list[Chunk]:
    """Group blocks into chunks.

    Chunks never span a page or a section change, so each chunk has one page number and one
    section title that citations can point at. Overlap is added only within the same group.
    """
    chunks: list[Chunk] = []
    group: list[str] = []
    group_tokens = 0
    group_key: tuple[int | None, str | None] | None = None
    previous_tail = ""

    def flush() -> None:
        nonlocal group, group_tokens, previous_tail
        if not group or group_key is None:
            group, group_tokens = [], 0
            return
        body = "\n\n".join(group)
        content = f"{previous_tail}\n\n{body}".strip() if previous_tail else body
        chunks.append(
            Chunk(
                index=len(chunks),
                content=content,
                page_number=group_key[0],
                section_title=group_key[1],
                token_count=counter(content),
            )
        )
        previous_tail = _overlap_tail(body, config.overlap_tokens)
        group, group_tokens = [], 0

    for block in blocks:
        text = block.text.strip()
        if not text:
            continue
        key = (block.page_number, block.section_title)
        if group_key is not None and key != group_key:
            flush()
            previous_tail = ""  # never carry overlap across a page/section boundary
        group_key = key
        # Reserve room for the overlap prefix so chunks stay within max_tokens.
        budget = max(config.max_tokens - config.overlap_tokens, 10)
        for piece in _split_long(text, budget, counter):
            piece_tokens = counter(piece)
            if group and group_tokens + piece_tokens > budget:
                flush()
            group.append(piece)
            group_tokens += piece_tokens
    flush()
    return chunks
