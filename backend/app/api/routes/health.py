"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.session import get_db

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Report API and PostgreSQL database connectivity status."""
    settings = get_settings()
    db_status = "connected"
    db_detail = None
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = "unavailable"
        db_detail = str(exc.__class__.__name__)

    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "database": db_status,
        "database_detail": db_detail,
    }

