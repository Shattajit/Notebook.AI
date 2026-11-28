"""Reciprocal Rank Fusion and keyword-query building. Pure functions."""

from __future__ import annotations

import re
from collections.abc import Hashable, Sequence

_WORD = re.compile(r"[A-Za-z0-9]{2,}")
_STOPWORDS = frozenset(
    "the an and or but if of to in on at by for with from as is are was were be been being "
    "this that these those it its what which who whom whose when where why how do does did "
    "can could should would may might will shall about into over under than then so such not "
    "no yes you your we our they their he she his her i me my".split()
)


def reciprocal_rank_fusion[K: Hashable](
    rankings: Sequence[Sequence[K]], k: int = 60
) -> list[tuple[K, float]]:
    """Fuse several best-first rankings. Higher score is better; ties keep first-seen order."""
    scores: dict[K, float] = {}
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + position)
    return sorted(scores.items(), key=lambda pair: pair[1], reverse=True)


def keyword_terms(question: str, limit: int = 12) -> list[str]:
    """Distinct meaningful words, safe to put in a tsquery (letters and digits only)."""
    seen: list[str] = []
    for word in _WORD.findall(question.lower()):
        if word not in _STOPWORDS and word not in seen:
            seen.append(word)
    return seen[:limit]


def to_or_tsquery(question: str) -> str | None:
    terms = keyword_terms(question)
    return " | ".join(terms) if terms else None
