"""Password hashing, JWT token handling, and safe path utilities."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import bcrypt
import jwt

from backend.app.core.config import get_settings
from backend.app.core.exceptions import AppError, AuthenticationError

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt with a fresh salt."""
    if not plain_password or len(plain_password) < 8:
        raise AppError("Password must be at least 8 characters long.", status_code=422)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def create_access_token(
    subject: str,
    expires_delta_minutes: int | None = None,
) -> str:
    """Create a signed HS256 JWT access token."""
    settings = get_settings()
    expire_minutes = expires_delta_minutes or settings.access_token_expire_minutes
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "iat": now,
        "exp": now + timedelta(minutes=expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        if not payload.get("sub"):
            raise AuthenticationError("Invalid authentication token subject.")
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Authentication token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.") from exc


def sanitize_filename(raw_filename: str) -> str:
    """Strip path components and unsafe characters from an uploaded filename."""
    if not raw_filename or "\x00" in raw_filename:
        raise AppError("Invalid filename.", status_code=400, code="invalid_filename")

    if ".." in raw_filename or "/" in raw_filename or "\\" in raw_filename:
        # Reject explicit path traversal attempts rather than silently normalizing
        # suspicious paths.
        base = Path(raw_filename).name
        if ".." in raw_filename or raw_filename.startswith(("/", "\\")) or ":" in raw_filename:
            raise AppError(
                "Invalid file path detected.",
                status_code=400,
                code="invalid_filename",
            )
        raw_filename = base

    cleaned = _SAFE_FILENAME_RE.sub("_", Path(raw_filename).name).strip("._")
    if not cleaned:
        cleaned = f"upload_{uuid.uuid4().hex[:8]}"
    return cleaned


def resolve_safe_user_path(base_dir: Path, user_id: str, filename: str) -> Path:
    """Resolve an isolated per-user storage path and guard against traversal."""
    safe_name = sanitize_filename(filename)
    user_dir = (base_dir / str(user_id)).resolve()
    user_dir.mkdir(parents=True, exist_ok=True)
    target = (user_dir / f"{uuid.uuid4().hex[:12]}_{safe_name}").resolve()
    if not target.is_relative_to(user_dir):
        raise AppError("Path traversal attempt rejected.", status_code=400, code="invalid_path")
    return target

