"""Citation resolution: find [n] markers, drop invalid ones, pick supporting quotes. Pure."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.modules.knowledge.domain.ranking import keyword_terms

_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
QUOTE_MAX_CHARS = 400


@dataclass(frozen=True)
class ResolvedAnswer:
    text: str  # answer with invalid citation markers removed
    numbers: list[int]  # valid, de-duplicated, in order of first appearance
    sentences: dict[int, str]  # number -> answer sentence(s) that cite it


def resolve_markers(answer: str, source_count: int) -> ResolvedAnswer:
    numbers: list[int] = []
    sentences: dict[int, list[str]] = {}

    def keep_valid(match: re.Match[str]) -> str:
        found = [int(n) for n in re.split(r"\s*,\s*", match.group(1))]
        valid = [n for n in found if 1 <= n <= source_count]
        if not valid:
            return ""
        return "[" + ", ".join(str(n) for n in valid) + "]" if len(valid) > 1 else f"[{valid[0]}]"

    text = _MARKER.sub(keep_valid, answer)
    text = re.sub(r"[ \t]+([.,;:!?])", r"\1", re.sub(r"[ \t]{2,}", " ", text)).strip()

    previous = ""
    for sentence in (s for s in _SENTENCE.split(text) if s.strip()):
        plain = _MARKER.sub("", sentence).strip()
        # Models often put the marker after the full stop ("... sponge. [1]"); the marker then
        # lands in a sentence of its own and belongs to the sentence before it.
        claimed = plain or previous
        for match in _MARKER.finditer(sentence):
            for n in (int(x) for x in re.split(r"\s*,\s*", match.group(1))):
                if n not in numbers:
                    numbers.append(n)
                sentences.setdefault(n, []).append(claimed)
        if plain:
            previous = plain
    return ResolvedAnswer(text, numbers, {n: " ".join(v) for n, v in sentences.items()})


def select_quote(chunk_text: str, answer_sentence: str, max_chars: int = QUOTE_MAX_CHARS) -> str:
    """The chunk sentence that best overlaps the answer sentence citing it (verbatim)."""
    candidates = [s.strip() for s in _SENTENCE.split(chunk_text) if s.strip()]
    if not candidates:
        return chunk_text[:max_chars]
    wanted = set(keyword_terms(answer_sentence, limit=50))
    best, best_score = candidates[0], -1
    for sentence in candidates:
        score = len(wanted & set(keyword_terms(sentence, limit=200)))
        if score > best_score:
            best, best_score = sentence, score
    return best[:max_chars]
