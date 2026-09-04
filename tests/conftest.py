"""Shared pytest fixtures."""
from __future__ import annotations

import pytest

from src.config.settings import Settings


@pytest.fixture
def settings(tmp_path) -> Settings:
    """In-memory SQLite-backed settings for tests (no file I/O)."""
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        app_timezone="Asia/Jakarta",
        working_hours_enabled=False,
        min_delay_seconds=0,
        max_delay_seconds=0,
        scheduler_poll_seconds=1,
    )


@pytest.fixture
def db_session(settings):
    """A fresh SQLAlchemy session over an in-memory database."""
    from src.repositories.database import init_db, new_session

    init_db(settings)
    session = new_session(settings)
    yield session
    session.close()
