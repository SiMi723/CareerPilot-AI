"""Core configuration and logging utilities for CareerPilot AI."""

from __future__ import annotations

import logging
import sys
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "CareerPilot AI"
    APP_ENV: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = (
        "postgresql+psycopg://careerpilot:careerpilot_dev_password@localhost:5432/careerpilot"
    )

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    LLM_TIMEOUT_SECONDS: int = 30
    LLM_MAX_RETRIES: int = 2

    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384

    RANK_WEIGHT_SEMANTIC: float = 0.45
    RANK_WEIGHT_SKILL: float = 0.30
    RANK_WEIGHT_KEYWORD: float = 0.15
    RANK_WEIGHT_PREFERENCE: float = 0.10

    MAX_UPLOAD_SIZE_MB: int = 5
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    RATE_LIMIT_PER_MINUTE: int = 60

    DATA_DIR: Path = Field(default_factory=lambda: ROOT_DIR / "data")
    EVALUATION_DIR: Path = Field(default_factory=lambda: ROOT_DIR / "evaluation")

    @field_validator("GEMINI_API_KEY", mode="before")
    @classmethod
    def strip_api_key(cls, value: str | None) -> str:
        if not value:
            return ""
        return value.strip()

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY != "your-gemini-api-key")

    @property
    def ranking_weights(self) -> dict[str, float]:
        weights = {
            "semantic": max(0.0, self.RANK_WEIGHT_SEMANTIC),
            "skill": max(0.0, self.RANK_WEIGHT_SKILL),
            "keyword": max(0.0, self.RANK_WEIGHT_KEYWORD),
            "preference": max(0.0, self.RANK_WEIGHT_PREFERENCE),
        }
        total = sum(weights.values())
        if total <= 0:
            return {"semantic": 0.45, "skill": 0.30, "keyword": 0.15, "preference": 0.10}
        return {k: v / total for k, v in weights.items()}


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


def configure_logging(level: str | None = None) -> None:
    """Configure structured, secret-safe logging."""
    settings = get_settings()
    log_level = (level or settings.LOG_LEVEL).upper()
    logging.basicConfig(
        level=getattr(logging, log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
        force=True,
    )
    # Reduce noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
