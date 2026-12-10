"""In-memory sliding-window rate limiter for authentication, registration, and AI quotas."""

from __future__ import annotations

import hashlib
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from backend.app.core.config import get_settings
from backend.app.core.exceptions import AuthenticationError, RateLimitError
from backend.app.core.security import decode_access_token


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Clear all recorded rate-limit counters (useful in automated tests)."""
        with self._lock:
            self._hits.clear()

    def check(
        self,
        key: str,
        max_requests: int,
        window_seconds: int = 60,
        message_prefix: str = "Rate limit exceeded",
    ) -> None:
        """Record a request or raise RateLimitError if the quota is exceeded."""
        self.check_many([(key, max_requests, window_seconds, message_prefix)])

    def check_many(
        self,
        rules: list[tuple[str, int, int, str]],
    ) -> None:
        """Atomically evaluate multiple rate-limit windows before recording any hit."""
        now = time.monotonic()
        with self._lock:
            for key, max_requests, window_seconds, message_prefix in rules:
                if max_requests <= 0:
                    continue
                cutoff = now - window_seconds
                bucket = self._hits[key]
                while bucket and bucket[0] < cutoff:
                    bucket.popleft()
                if len(bucket) >= max_requests:
                    retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                    raise RateLimitError(
                        message=f"{message_prefix}. Retry in {retry_after} seconds.",
                        retry_after_seconds=retry_after,
                    )

            for key, max_requests, _, _ in rules:
                if max_requests > 0:
                    self._hits[key].append(now)


rate_limiter = SlidingWindowRateLimiter()


def _client_identifier(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def _ai_actor_identifier(request: Request) -> str:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        try:
            payload = decode_access_token(token)
            return f"user:{payload['sub']}"
        except AuthenticationError:
            digest = hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]
            return f"tok:{digest}"
    return f"ip:{_client_identifier(request)}"


def limit_auth_requests(request: Request) -> None:
    """Dependency enforcing rate limits on login requests."""
    settings = get_settings()
    key = f"auth:{_client_identifier(request)}"
    rate_limiter.check(key, max_requests=settings.auth_rate_limit_per_minute, window_seconds=60)


def limit_register_requests(request: Request) -> None:
    """Dependency enforcing per-minute and daily per-IP registration limits."""
    settings = get_settings()
    ip = _client_identifier(request)
    rate_limiter.check_many(
        [
            (f"auth:{ip}", settings.auth_rate_limit_per_minute, 60, "Rate limit exceeded"),
            (
                f"register_daily:{ip}",
                settings.register_daily_limit_per_ip,
                86400,
                "Daily registration limit exceeded for this IP",
            ),
        ]
    )


def limit_ai_requests(request: Request) -> None:
    """Dependency enforcing per-minute, per-user daily, and global daily AI limits."""
    settings = get_settings()
    actor = _ai_actor_identifier(request)
    rate_limiter.check_many(
        [
            (
                f"ai_min:{actor}",
                settings.ai_rate_limit_per_minute,
                60,
                "AI request rate limit exceeded",
            ),
            (
                f"ai_day:{actor}",
                settings.ai_daily_limit_per_user,
                86400,
                "Daily personal AI request limit reached",
            ),
            (
                "ai_global_day",
                settings.ai_global_daily_limit,
                86400,
                "Global daily AI quota protection limit reached; non-AI features remain available",
            ),
        ]
    )
