"""Regression tests for the 2026-09-05 working-hours hot-reload bug.

Why: previously the worker captured an `eff_settings` snapshot at boot.
``is_within_working_hours`` used ``settings.working_hours_start`` /
``settings.working_hours_end`` / ``settings.working_days_list`` from that
snapshot — even when the user edited the window via the Settings page after
the worker booted. This produced a "stuck window" where the worker kept
blocking sends against the OLD window (or worse, sending outside the NEW one).

The fix: `_resolve_wh_params` consults a `_reload_wh_from_db` callback attached
to the worker's settings instance. The worker attaches that callback in its
constructor (see `worker._attach_wh_reloader`). These tests prove the fix
without standing up the full pipeline.
"""
from __future__ import annotations

import os
import tempfile

import pytest


@pytest.fixture
def fresh_db():
    """Per-test SQLite DB + clean module state."""
    import src.repositories.database as db_mod

    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    if db_mod._engine is not None:
        try:
            db_mod._engine.dispose()
        except Exception:
            pass
    db_mod._engine = None
    db_mod._session_factory = None
    try:
        from src.config.settings import Settings

        s = Settings(
            database_url=f"sqlite:///{path}",
            app_timezone="Asia/Jakarta",
            working_hours_enabled=False,
            working_hours_start="00:00",
            working_hours_end="23:59",
            working_days="mon,tue,wed,thu,fri,sat,sun",
        )
        from src.repositories.database import init_db, get_session_factory

        init_db(s)
        factory = get_session_factory(s)
        yield s, factory
    finally:
        if db_mod._engine is not None:
            try:
                db_mod._engine.dispose()
            except Exception:
                pass
        db_mod._engine = None
        db_mod._session_factory = None
        try:
            os.unlink(path)
        except OSError:
            pass


def _set_wh(sess, *, enabled=None, start=None, end=None, days=None):
    from src.domain.models import AppConfig

    rows = {
        "working_hours_enabled": enabled,
        "working_hours_start": start,
        "working_hours_end": end,
        "working_days": days,
    }
    for k, v in rows.items():
        if v is None:
            continue
        existing = sess.query(AppConfig).filter_by(config_key=k).first()
        if existing is None:
            sess.add(AppConfig(config_key=k, config_value=v))
        else:
            existing.config_value = v
    sess.commit()


def test_resolve_wh_uses_reloader_when_attached(fresh_db):
    """When ``_reload_wh_from_db`` is attached, helper uses its values,
    NOT the snapshot values from the Settings object."""
    from datetime import datetime, timezone

    s, factory = fresh_db
    sess = factory()
    try:
        _set_wh(sess, enabled="true", start="00:00", end="16:10", days="mon,tue,wed,thu,fri,sat,sun")

        from src.scheduler.worker import _attach_wh_reloader

        s2 = _attach_wh_reloader(s, factory)
        # Pretend the snapshot has DIFFERENT stale values (would happen if the
        # user edited WH AFTER boot).
        s2.working_hours_start = "08:00"
        s2.working_hours_end = "17:00"
        s2.working_days_list  # noqa: B018 — keep property alive

        # Update DB to fresh values.
        _set_wh(sess, start="00:00", end="16:10")

        from src.services.working_hours import _resolve_wh_params

        start, end, days = _resolve_wh_params(s2)
        assert start == "00:00", f"expected fresh DB value, got {start}"
        assert end == "16:10", f"expected fresh DB value, got {end}"
        assert "sat" in days
    finally:
        sess.close()


def test_resolve_wh_falls_back_when_no_reloader(fresh_db):
    """When ``_reload_wh_from_db`` is NOT attached, helper uses the snapshot.
    This is the legacy behavior used by non-worker callers (UI preview, etc.)."""
    from src.services.working_hours import _resolve_wh_params

    s, _factory = fresh_db
    # Snapshot has stale end time.
    s.working_hours_start = "08:00"
    s.working_hours_end = "17:00"

    start, end, days = _resolve_wh_params(s)
    assert start == "08:00"
    assert end == "17:00"
    assert "mon" in days


def test_worker_picks_up_hot_reload_change_after_boot(fresh_db):
    """End-to-end: build a Worker with snapshot WH (08:00-17:00), then update
    DB WH to (00:00-23:59). The guard's is_within_working_hours call must
    use the FRESH DB values, not the snapshot."""
    from datetime import datetime, timezone

    s, factory = fresh_db
    sess = factory()
    try:
        # Seed DB with the FRESH window (covers all day).
        _set_wh(sess, enabled="true", start="00:00", end="23:59", days="mon,tue,wed,thu,fri,sat,sun")

        # Build a Settings object whose SNAPSHOT says 08:00-17:00 — this is
        # the boot-time `eff_settings` that no longer matches the DB.
        s.working_hours_start = "08:00"
        s.working_hours_end = "17:00"
        s.working_hours_enabled = False  # snapshot says OFF

        from src.scheduler.worker import _attach_wh_reloader
        from src.services.working_hours import is_within_working_hours

        s2 = _attach_wh_reloader(s, factory)

        # Now: 23:30 WIB (16:30 UTC). 23:30 > 17:00 (snapshot end), so
        # snapshot says outside. But DB end=23:59, so fresh says inside.
        forced = datetime(2030, 1, 1, 16, 30, 0, tzinfo=timezone.utc)
        within = is_within_working_hours(forced, s2, enabled=True)
        assert within is True, "is_within must use fresh DB values (00:00-23:59), not snapshot 08:00-17:00"
    finally:
        sess.close()


def test_worker_attach_is_idempotent(fresh_db):
    """Attaching the reloader twice should not stack handlers — the second
    call overwrites the first. (Sanity check for any future hot-path code.)"""
    s, factory = fresh_db
    from src.scheduler.worker import _attach_wh_reloader

    s1 = _attach_wh_reloader(s, factory)
    s2 = _attach_wh_reloader(s, factory)
    assert getattr(s1, "_reload_wh_from_db", None) is getattr(s2, "_reload_wh_from_db", None)