"""
Ciel — Application Settings

Loads configuration from environment variables (prefixed CIEL_)
and/or a .env file. Provides a singleton accessor.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Immutable application configuration."""

    model_config = SettingsConfigDict(
        env_prefix="CIEL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── API ──────────────────────────────────────────────────
    app_name: str = "Ciel"
    app_version: str = "0.1.0"
    host: str = "127.0.0.1"
    port: int = 8000
    debug: bool = False

    # ── Paths ────────────────────────────────────────────────
    default_downloads_path: str = str(
        Path.home() / "Downloads"
    )

    # ── Safety ───────────────────────────────────────────────
    execution_timeout_seconds: int = 30

    # ── Execution System (Phase 3) ───────────────────────────
    default_max_retries: int = 2
    default_task_timeout_seconds: float = 30.0
    max_parallel_tasks: int = 4

    # ── Logging ──────────────────────────────────────────────
    log_level: str = "INFO"
    log_format: str = "json"  # "json" | "console"

    # ── Memory Layer (Phase 4) ───────────────────────────────
    memory_db_path: str = str(
        Path(__file__).resolve().parent.parent / "data" / "memory.db"
    )
    memory_write_timeout_seconds: float = 0.5  # [C1] 500ms hard limit


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached, immutable Settings singleton."""
    return Settings()
