"""Application settings loaded from environment variables (.env).

Why: single source of truth for runtime configuration, per Project.md Section 14.
Secrets (token, webhook secret) are read from env only and never hardcoded.
"""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root = two levels up from this file (src/config/settings.py -> project root)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """All runtime configuration for WA-Bulk."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_env: str = "development"
    app_timezone: str = "Asia/Jakarta"
    database_url: str = "sqlite:///data/wa_bulk.db"
    log_level: str = "INFO"
    # DB Pool settings for SQLite/PostgreSQL
    db_pool_size: int = 5
    db_pool_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_pool_recycle: int = 3600

    # OpenWA — real container at 2785, session wa-blast-test
    openwa_base_url: str = "http://localhost:2785"
    openwa_api_token: str = "change_me"
    openwa_session_id: str = "***REDACTED"
    openwa_timeout_seconds: int = 30

    # Webhook — must be host.docker.internal so OpenWA container can reach host
    webhook_secret: str = "change_me"
    webhook_public_url: str = "http://host.docker.internal:8502/webhook/openwa"
    webhook_port: int = 8502

    # Scheduler
    scheduler_poll_seconds: int = 15

    # Guard
    max_messages_per_minute: int = 10
    max_messages_per_hour: int = 100
    max_messages_per_day: int = 500
    min_delay_seconds: int = 5
    max_delay_seconds: int = 15
    batch_size: int = 10
    cooldown_after_consecutive_failures: int = 5
    cooldown_seconds: int = 900
    max_retries: int = 3
    retry_backoff_seconds: int = 60

    # Working hours
    working_hours_enabled: bool = False
    working_hours_start: str = "00:00"
    working_hours_end: str = "23:59"
    working_days: str = "mon,tue,wed,thu,fri,sat,sun"

    @property
    def working_days_list(self) -> list[str]:
        """Parsed list of ISO weekday abbreviations (lowercase, 3-letter)."""
        return [d.strip().lower() for d in self.working_days.split(",") if d.strip()]

    @property
    def sqlite_path(self) -> Path | None:
        """Absolute path to the SQLite file, if using SQLite."""
        url = self.database_url
        if url.startswith("sqlite:///"):
            raw = url[len("sqlite:///"):]
            # Handle sqlite:/// .../file.db (absolute) vs relative
            p = Path(raw)
            if not p.is_absolute():
                p = PROJECT_ROOT / p
            return p
        return None


def load_settings() -> Settings:
    """Return the effective settings, loading the .env file if present."""
    return Settings()
