"""Rate limiting behind a small interface (in-memory now; swappable, e.g. for Redis later)."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Protocol


class RateLimiter(Protocol):
    def check(self, key: str) -> float | None:
        """Record an attempt. Return seconds to wait if the limit is exceeded, else None."""


class InMemoryRateLimiter:
    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self._max = max_attempts
        self._window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> float | None:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and now - hits[0] >= self._window:
            hits.popleft()
        if len(hits) >= self._max:
            return max(self._window - (now - hits[0]), 1.0)
        hits.append(now)
        return None
