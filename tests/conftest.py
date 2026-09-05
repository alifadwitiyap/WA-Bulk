"""Shared pytest fixtures."""
from __future__ import annotations

import pytest

from src.config.settings import Settings


@pytest.fixture(autouse=True)
def _reset_globals_between_tests():
    """Reset module-cached engine + init flag + st.session_state between tests.

    Three pieces of module/Streamlit state are correct for the running app
    (single engine, one URL, one browser session) but cause test pollution
    when many tests share a process:

    - get_engine() module-caches a single SQLAlchemy engine
    - init_db() caches per-(engine, URL) to skip re-creation
    - st.session_state carries Streamlit state across reruns (and tests)
    - _guard_status_cache lives in st.session_state and would leak kill_switch
      state from one test to the next
    - _openwa_health_cache ditto (we never want a stale OpenWA status in tests)

    Production code should never need this fixture; tests run with a clean
    slate before and after each invocation.
    """
    from src.repositories.database import _reset_engine_cache_for_tests

    _reset_engine_cache_for_tests()
    # Clear any st.session_state carried over from a previous test
    try:
        import streamlit as st

        for key in list(st.session_state.keys()):
            del st.session_state[key]
    except Exception:
        # Bare mode: st.session_state is unavailable, ignore
        pass
    yield
    _reset_engine_cache_for_tests()
    try:
        import streamlit as st

        for key in list(st.session_state.keys()):
            del st.session_state[key]
    except Exception:
        pass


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
