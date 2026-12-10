"""In-memory sliding-window rate limiter for authentication and AI endpoints."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from backend.app.core.config import get_settings
from backend.app.core.exceptions import RateLimitError


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Clear all recorded rate-limit counters (useful in automated tests)."""
        with self._lock:
            self._hits.clear()

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> None:
        """Record a request or raise RateLimitError if the quota is exceeded."""
        if max_requests <= 0:
            return
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                raise RateLimitError(
                    message=f"Rate limit exceeded. Retry in {retry_after} seconds.",
                    retry_after_seconds=retry_after,
                )
            bucket.append(now)


rate_limiter = SlidingWindowRateLimiter()


def _client_identifier(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def limit_auth_requests(request: Request) -> None:
    """Dependency enforcing rate limits on login and registration routes."""
    settings = get_settings()
    key = f"auth:{_client_identifier(request)}"
    rate_limiter.check(key, max_requests=settings.auth_rate_limit_per_minute, window_seconds=60)


def limit_ai_requests(request: Request) -> None:
    """Dependency enforcing rate limits on expensive LLM endpoints."""
    settings = get_settings()
    auth_header = request.headers.get("authorization", "")[-16:]
    key = f"ai:{_client_identifier(request)}:{auth_header}"
    rate_limiter.check(key, max_requests=settings.ai_rate_limit_per_minute, window_seconds=60)

