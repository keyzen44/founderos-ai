"""In-process sliding-window rate limiter.

Suitable for a single application process. Multi-worker or multi-instance
deployments need a shared store (for example Redis); that is noted as a
known limitation in the README.
"""

import threading
import time
from collections import defaultdict, deque

from app.core.errors import RateLimitedError


MAX_TRACKED_KEYS = 10_000  # above this, keys whose window has passed are dropped


class RateLimiter:
    def __init__(self, max_tracked_keys: int = MAX_TRACKED_KEYS) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._windows: dict[str, int] = {}
        self._max_tracked_keys = max_tracked_keys
        self._lock = threading.Lock()

    def _forget_idle(self, now: float) -> None:
        """Drop keys with no hit inside their own window, so memory follows recent traffic, not every client ever seen."""
        for key in list(self._hits):
            hits = self._hits[key]
            if not hits or hits[-1] <= now - self._windows.get(key, 0):
                del self._hits[key]
                self._windows.pop(key, None)

    def tracked_keys(self) -> int:
        return len(self._hits)

    def hit(self, key: str, limit: int, window_seconds: int) -> None:
        """Record one hit for ``key``; raise RateLimitedError when over the limit."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if key not in self._hits and len(self._hits) >= self._max_tracked_keys:
                self._forget_idle(now)
            self._windows[key] = window_seconds
            hits = self._hits[key]
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = max(1, int(window_seconds - (now - hits[0])))
                raise RateLimitedError(
                    "Too many attempts. Please wait a moment and try again.",
                    details=[{"retry_after_seconds": retry_after}],
                )
            hits.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
            self._windows.clear()


rate_limiter = RateLimiter()
