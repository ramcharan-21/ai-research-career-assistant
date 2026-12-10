"""Rate limiter combining fast in-memory burst windows with persistent DB daily quotas."""

from __future__ import annotations

import hashlib
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.exceptions import AuthenticationError, RateLimitError
from backend.app.core.security import decode_access_token
from backend.app.db.models import UsageQuotaEvent
from backend.app.db.session import get_db


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter with persistent test epoch support."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self.reset_utc: datetime = datetime(1970, 1, 1, tzinfo=timezone.utc)

    def reset(self) -> None:
        """Clear recorded counters and advance the test epoch."""
        with self._lock:
            self._hits.clear()
            self.reset_utc = datetime.now(timezone.utc)

    def clear_memory_only(self) -> None:
        """Simulate a backend process restart (clears RAM buckets while keeping DB history)."""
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
        """Atomically evaluate multiple in-memory windows before recording any hit."""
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


def _check_and_record_persistent_quotas(
    db: Session,
    rules: list[tuple[str, str, int, int, str]],
) -> None:
    """Enforce and persist daily quotas in PostgreSQL so limits survive backend restarts."""
    now = datetime.now(timezone.utc)
    for scope, actor_key, max_requests, window_seconds, message_prefix in rules:
        if max_requests <= 0:
            continue
        cutoff = max(now - timedelta(seconds=window_seconds), rate_limiter.reset_utc)
        count = (
            db.scalar(
                select(func.count())
                .select_from(UsageQuotaEvent)
                .where(
                    UsageQuotaEvent.scope == scope,
                    UsageQuotaEvent.actor_key == actor_key,
                    UsageQuotaEvent.created_at >= cutoff,
                )
            )
            or 0
        )
        if count >= max_requests:
            raise RateLimitError(
                message=f"{message_prefix}. Retry later.",
                retry_after_seconds=3600,
            )

    for scope, actor_key, max_requests, _, _ in rules:
        if max_requests > 0:
            db.add(UsageQuotaEvent(scope=scope, actor_key=actor_key, created_at=now))
    db.commit()


def limit_auth_requests(request: Request) -> None:
    """Dependency enforcing per-minute rate limits on login requests."""
    settings = get_settings()
    key = f"auth:{_client_identifier(request)}"
    rate_limiter.check(key, max_requests=settings.auth_rate_limit_per_minute, window_seconds=60)


def limit_register_requests(request: Request, db: Session = Depends(get_db)) -> None:
    """Dependency enforcing per-minute burst and persistent 24h per-IP registration limits."""
    settings = get_settings()
    ip = _client_identifier(request)
    rate_limiter.check(
        f"auth:{ip}",
        max_requests=settings.auth_rate_limit_per_minute,
        window_seconds=60,
        message_prefix="Rate limit exceeded",
    )
    _check_and_record_persistent_quotas(
        db,
        [
            (
                "register_daily",
                ip,
                settings.register_daily_limit_per_ip,
                86400,
                "Daily registration limit exceeded for this IP",
            )
        ],
    )


def limit_ai_requests(request: Request, db: Session = Depends(get_db)) -> None:
    """Enforce per-minute burst limits and persistent daily per-user and global AI quotas."""
    settings = get_settings()
    actor = _ai_actor_identifier(request)
    rate_limiter.check(
        f"ai_min:{actor}",
        max_requests=settings.ai_rate_limit_per_minute,
        window_seconds=60,
        message_prefix="AI request rate limit exceeded",
    )
    _check_and_record_persistent_quotas(
        db,
        [
            (
                "ai_user_daily",
                actor,
                settings.ai_daily_limit_per_user,
                86400,
                "Daily personal AI request limit reached",
            ),
            (
                "ai_global_daily",
                "global",
                settings.ai_global_daily_limit,
                86400,
                "Global daily AI quota protection limit reached; non-AI features remain available",
            ),
        ],
    )
