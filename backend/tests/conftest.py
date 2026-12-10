"""Pytest fixtures for isolated backend API and integration testing."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from chromadb.api.client import SharedSystemClient
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure Settings validates PostgreSQL URL cleanly even during unit test startup
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/career_assistant_test",
)
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-unit-tests-only-32chars")

from backend.app.core.config import get_settings
from backend.app.core.rate_limit import rate_limiter
from backend.app.db.base import Base
from backend.app.db import models  # noqa: F401
from backend.app.db.session import get_db
from backend.app.main import app


@pytest.fixture()
def test_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate per-user storage directories into a pytest temp directory."""
    settings = get_settings()
    monkeypatch.setattr(settings, "storage_root", tmp_path / "storage")
    settings.resumes_storage_dir.mkdir(parents=True, exist_ok=True)
    settings.user_knowledge_dir.mkdir(parents=True, exist_ok=True)
    settings.user_vector_store_dir.mkdir(parents=True, exist_ok=True)
    yield tmp_path / "storage"
    SharedSystemClient.clear_system_cache()


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated in-memory test database session with foreign keys enabled."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session, test_storage: Path) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient wired to the isolated test DB session."""
    rate_limiter.reset()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

