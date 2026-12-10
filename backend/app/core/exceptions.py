"""Structured domain exceptions and FastAPI exception handlers."""

from __future__ import annotations

import re
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.app.core.logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """Base application error serialized into structured JSON responses."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "bad_request",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication failed.") -> None:
        super().__init__(message=message, status_code=401, code="unauthorized")


class AuthorizationError(AppError):
    def __init__(self, message: str = "You do not have access to this resource.") -> None:
        super().__init__(message=message, status_code=403, code="forbidden")


class NotFoundError(AppError):
    def __init__(self, message: str = "Requested resource was not found.") -> None:
        super().__init__(message=message, status_code=404, code="not_found")


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict.") -> None:
        super().__init__(message=message, status_code=409, code="conflict")


class PayloadTooLargeError(AppError):
    def __init__(self, message: str = "Uploaded file exceeds maximum allowed size.") -> None:
        super().__init__(message=message, status_code=413, code="payload_too_large")


class ExternalServiceError(AppError):
    def __init__(self, message: str = "Upstream AI service failed.") -> None:
        super().__init__(message=message, status_code=502, code="external_service_error")


class RateLimitError(AppError):
    def __init__(
        self,
        message: str = "Rate limit exceeded.",
        retry_after_seconds: int = 60,
    ) -> None:
        super().__init__(
            message=message,
            status_code=429,
            code="rate_limit_exceeded",
            details={"retry_after_seconds": retry_after_seconds},
        )
        self.retry_after_seconds = retry_after_seconds


_SECRET_RE = re.compile(r"(AIza[0-9A-Za-z\-_]{20,}|postgresql\+psycopg://[^\s]+)")
_WIN_PATH_RE = re.compile(r"[A-Za-z]:\\[^\s\"']+")


def redact_sensitive_text(text: str) -> str:
    """Redact API keys, database URLs, and local filesystem paths."""
    cleaned = _SECRET_RE.sub("[REDACTED]", text)
    cleaned = _WIN_PATH_RE.sub("[LOCAL_PATH]", cleaned)
    return cleaned


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global exception handlers returning uniform JSON error payloads."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        headers = {}
        if isinstance(exc, RateLimitError):
            headers["Retry-After"] = str(exc.retry_after_seconds)
        return JSONResponse(
            status_code=exc.status_code,
            headers=headers,
            content={
                "error": {
                    "code": exc.code,
                    "message": redact_sensitive_text(exc.message),
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "http_error",
                    "message": redact_sensitive_text(str(exc.detail)),
                    "details": None,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                    "details": exc.errors(),
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled backend exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_server_error",
                    "message": "An unexpected internal error occurred.",
                    "details": None,
                }
            },
        )

