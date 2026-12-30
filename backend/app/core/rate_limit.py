"""In-process sliding-window rate limiter.

Suitable for a single application process. Multi-worker or multi-instance
deployments need a shared store (for example Redis); that is noted as a
known limitation in the README.
"""

import threading
import time
from collections import defaultdict, deque

from app.core.errors import RateLimitedError


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> None:
        """Record one hit for ``key``; raise RateLimitedError when over the limit."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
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


rate_limiter = RateLimiter()
