"""Centralized application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CAREER_ASSISTANT_ENV = PROJECT_ROOT / "career_assistant" / ".env"

# Load existing career_assistant/.env non-destructively so Google ADK finds
# the existing Gemini credentials without reading, logging, or overwriting them.
if CAREER_ASSISTANT_ENV.exists():
    load_dotenv(dotenv_path=CAREER_ASSISTANT_ENV, override=False)


class Settings(BaseSettings):
    """Application runtime configuration."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Research & Career Assistant API"
    app_version: str = "0.6.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # PostgreSQL connection string (must be PostgreSQL in non-test environments)
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/career_assistant",
        alias="DATABASE_URL",
    )

    # JWT configuration
    jwt_secret_key: str = Field(
        default="change-me-in-production-use-strong-random-secret",
        alias="JWT_SECRET_KEY",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    # CORS
    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"],
    )

    # File uploads, request size & rate limits
    max_upload_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_json_body_bytes: int = 1 * 1024 * 1024  # 1 MB
    auth_rate_limit_per_minute: int = 20
    register_daily_limit_per_ip: int = 10
    max_registered_users: int = 250
    ai_rate_limit_per_minute: int = 30
    ai_daily_limit_per_user: int = 50
    ai_global_daily_limit: int = 300
    storage_root: Path = PROJECT_ROOT / "backend_storage"

    @field_validator("database_url")
    @classmethod
    def validate_postgresql_url(cls, value: str) -> str:
        if not value.startswith("postgresql"):
            raise ValueError(
                "DATABASE_URL must target PostgreSQL (e.g. postgresql+psycopg://...)."
            )
        return value

    @model_validator(mode="after")
    def validate_production_secret(self) -> "Settings":
        if (
            self.environment.lower() == "production"
            and (
                not self.jwt_secret_key
                or self.jwt_secret_key == "change-me-in-production-use-strong-random-secret"
                or len(self.jwt_secret_key) < 32
            )
        ):
            raise ValueError(
                "JWT_SECRET_KEY must be at least 32 characters and non-default in production."
            )
        return self

    @property
    def resumes_storage_dir(self) -> Path:
        return self.storage_root / "resumes"

    @property
    def user_knowledge_dir(self) -> Path:
        return self.storage_root / "knowledge_docs"

    @property
    def user_vector_store_dir(self) -> Path:
        return self.storage_root / "vector_stores"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    settings = Settings()
    settings.resumes_storage_dir.mkdir(parents=True, exist_ok=True)
    settings.user_knowledge_dir.mkdir(parents=True, exist_ok=True)
    settings.user_vector_store_dir.mkdir(parents=True, exist_ok=True)
    return settings

