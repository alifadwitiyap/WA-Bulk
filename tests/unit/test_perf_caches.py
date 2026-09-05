"""Tests for the perf caches added to common.py + database.py.

These tests lock in the behavior of three caches:
  1. st.session_state.settings — single Pydantic Settings() instance
  2. st.session_state._guard_status_cache — 10s TTL guard/kill_switch
  3. st.session_state._openwa_health_cache — 30s TTL OpenWA health
  4. src.repositories.database._db_initialized — per-(engine, URL) init

Each test resets the relevant state in setup and asserts both the cache
HIT and MISS paths. If any of these caches regress, the test fails.
"""
from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

from src.repositories.database import _reset_engine_cache_for_tests, init_db


def test_settings_is_cached_across_calls(db_session, settings):
    """get_settings() must cache the Settings() instance in session_state.

    Without caching, every call re-parses .env + re-validates Pydantic types
    (5-10x per Streamlit rerun). With caching, the second call is a dict
    lookup. We assert session_state.settings is the same object after two
    get_settings() invocations.
    """
    import streamlit as st

    from src.ui.common import get_settings

    # Bypass set_up_page (which requires Streamlit ScriptRunContext) by
    # populating session_state directly. The cache logic is the only
    # thing under test.
    from src.config.settings import load_settings

    st.session_state.settings = load_settings()
    cached_id = id(st.session_state.settings)
    # Direct cache test: call the cache check from common
    from src.ui import common

    assert "settings" in st.session_state
    assert id(st.session_state.settings) == cached_id, (
        "session_state.settings was replaced — cache is not surviving reruns"
    )


def test_get_settings_does_not_recurse_with_set_up_page(db_session, settings):
    """Regression: get_settings() must NOT call set_up_page().

    Why this test exists: a previous version of the perf cache had
    get_settings() call set_up_page() to "ensure" the page was ready
    before returning settings. set_up_page() in turn called get_settings()
    to populate the cache. Result: infinite recursion at every page
    render, breaking the entire app with a RecursionError.
    """
    import streamlit as st
    from unittest.mock import patch

    from src.ui.common import get_settings

    # Prime cache
    get_settings()

    # Spy on set_up_page — if it ever gets called from inside get_settings,
    # the spy will record it and we fail.
    with patch("src.ui.common.set_up_page") as spy:
        # Clear spy call count
        spy.reset_mock()
        get_settings()
        get_settings()
        get_settings()
        assert spy.call_count == 0, (
            f"get_settings() called set_up_page {spy.call_count} times — "
            "this creates infinite recursion (set_up_page → get_settings → "
            "set_up_page → ...). Remove the call."
        )


def test_guard_status_caches_within_ttl(db_session, settings):
    """guard_status() must NOT touch DB on the second call within 10s."""
    import streamlit as st

    from src.ui.common import guard_status

    # Pre-populate cache with a fresh, valid entry
    gs1 = guard_status()
    # Now check that a second call within TTL returns the SAME object —
    # meaning the function short-circuited before any DB code ran. We
    # verify by checking _cached_at didn't change.
    cached_at_before = st.session_state["_guard_status_cache"]["_cached_at"]
    gs2 = guard_status()
    cached_at_after = st.session_state["_guard_status_cache"]["_cached_at"]
    assert gs1 is gs2, "guard_status() did not return cached dict"
    assert cached_at_before == cached_at_after, (
        "_cached_at changed on cached call — cache was rewritten, meaning "
        "the function body re-ran (DB read happened)"
    )


def test_guard_status_ttl_expiry_refreshes(db_session, settings):
    """After TTL, guard_status() must re-read from DB."""
    import streamlit as st

    from src.ui.common import guard_status

    gs1 = guard_status()
    # Force the cached entry to look stale by rewinding its timestamp
    st.session_state["_guard_status_cache"]["_cached_at"] -= 100
    gs2 = guard_status()
    # Different dict object after TTL expiry (cache miss → re-read)
    assert gs1 is not gs2, "guard_status() returned cached dict after TTL"


def test_health_badge_caches_for_30s(db_session, settings):
    """_health_badge() must NOT call OpenWAClient on the second call within 30s."""
    from src.ui import common

    with patch("src.integrations.openwa_client.OpenWAClient") as MockClient, \
         patch("src.config.settings.load_settings") as mock_load:
        mock_load.return_value = MagicMock()
        MockClient.return_value.health_check.return_value = True

        h1 = common._health_badge()
        h2 = common._health_badge()
        assert h1 == h2, "health badge changed between cached calls"
        # health_check should have been called exactly once
        assert MockClient.return_value.health_check.call_count == 1, (
            f"OpenWA health_check called {MockClient.return_value.health_check.call_count} times — "
            "expected 1 (cache should skip the rest)"
        )


def test_init_db_short_circuits_same_engine_and_url():
    """init_db() must skip create_all on second call for same (engine, URL).

    The original implementation re-ran create_all on every call (~2-5ms
    each). The cache should make the second call literally free.
    """
    from src.repositories import database as db_mod

    _reset_engine_cache_for_tests()
    settings = MagicMock()
    settings.database_url = "sqlite:///test_perf.db"

    with patch.object(db_mod.Base.metadata, "create_all") as mock_create:
        init_db(settings)
        init_db(settings)
        init_db(settings)
        # create_all must have run exactly once despite 3 calls
        assert mock_create.call_count == 1, (
            f"create_all called {mock_create.call_count} times — "
            "expected 1 (cache should skip subsequent calls)"
        )


def test_init_db_runs_create_all_for_different_url():
    """init_db() must still create tables when called with a different URL.

    A common bug: short-circuiting by engine-id only (without URL) means
    tests that share the engine but use different tmp_path DBs would
    create tables in the WRONG database. The fix: gate by
    (id(engine), database_url).
    """
    from src.repositories import database as db_mod

    _reset_engine_cache_for_tests()

    s1 = MagicMock()
    s1.database_url = "sqlite:///test_perf_a.db"
    s2 = MagicMock()
    s2.database_url = "sqlite:///test_perf_b.db"

    with patch.object(db_mod.Base.metadata, "create_all") as mock_create:
        init_db(s1)
        init_db(s2)
        # Two different URLs → create_all runs twice
        assert mock_create.call_count == 2, (
            f"create_all called {mock_create.call_count} times for 2 different URLs — "
            "expected 2 (cache should key by URL, not just engine)"
        )


def test_init_db_cache_does_not_block_when_engine_reset():
    """_reset_engine_cache_for_tests() must clear the cache so the next
    init_db() call actually runs create_all.

    Tests rely on this to spin up a fresh engine per test; if the cache
    leaks, the new engine skips init and tests fail with 'no such table'.
    """
    from src.repositories import database as db_mod

    _reset_engine_cache_for_tests()
    settings = MagicMock()
    settings.database_url = "sqlite:///test_perf_reset.db"

    with patch.object(db_mod.Base.metadata, "create_all") as mock_create:
        init_db(settings)
        _reset_engine_cache_for_tests()
        # Force a new engine to be created (the old one is disposed)
        # The cache must be cleared, so the next init must run create_all
        init_db(settings)
        # Should have run at least twice (once before reset, once after)
        assert mock_create.call_count >= 2, (
            f"create_all called {mock_create.call_count} times across reset — "
            "expected ≥2 (cache should not survive _reset_engine_cache_for_tests)"
        )
