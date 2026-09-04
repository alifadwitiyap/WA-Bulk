"""Unit tests for Working Hours + Guard enforcement.

Covers the 2026-09-03 guard bypass incident: Working Hours and Kill Switch
must be enforced BEFORE the atomic `reserve_attempt` claim, not after.
"""
from __future__ import annotations

import os
import tempfile
import uuid
from datetime import datetime, timezone

import pytest

from src.config.settings import Settings
from src.domain.enums import JobStatus, RecipientStatus
from src.domain.models import AppConfig, Job, RecipientMessage, utcnow
from src.integrations.openwa_client import SendResult
from src.repositories.database import get_session_factory, init_db
from src.scheduler.worker import Worker
from src.services.guard import SendingGuard


@pytest.fixture
def db_session():
    """In-memory SQLite + isolated test DB file."""
    import src.repositories.database as db_mod

    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    # Dispose any cached engine/factory from previous test or import.
    if db_mod._engine is not None:
        try:
            db_mod._engine.dispose()
        except Exception:
            pass
    db_mod._engine = None
    db_mod._session_factory = None
    try:
        s = Settings(
            database_url=f"sqlite:///{path}",
            openwa_base_url="http://127.0.0.1:9999",
            openwa_api_token="test",
            openwa_session_id="test-session",
            app_timezone="Asia/Jakarta",
            working_hours_enabled=False,
            working_hours_start="23:00",
            working_hours_end="23:59",
            working_days="mon,tue,wed,thu,fri,sat,sun",
            scheduler_poll_seconds=1,
            max_retries=0,
            retry_backoff_seconds=0,
            min_delay_seconds=0,
            max_delay_seconds=0,
        )
        init_db(s)
        factory = get_session_factory(s)
        sess = factory()
        try:
            yield sess, s, factory
        finally:
            sess.close()
            # Dispose engine to release file lock for the next test.
            if db_mod._engine is not None:
                try:
                    db_mod._engine.dispose()
                except Exception:
                    pass
            db_mod._engine = None
            db_mod._session_factory = None
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _stub_client():
    """OpenWAClient stub: never actually called if guard blocks."""

    class _Stub:
        def send_text(self, *args, **kwargs):  # pragma: no cover
            return SendResult(success=True, provider_message_id="stub")

        def health_check(self):  # pragma: no cover
            return True

        def ensure_session_started(self):  # pragma: no cover
            return True, "ready"

        def get_message_status(self, pid):  # pragma: no cover
            return None

    return _Stub()


def _make_job_and_recipient(sess, *, status=JobStatus.QUEUED.value, rstatus="queued"):
    job = Job(
        job_uuid=str(uuid.uuid4()),
        name="Test guard",
        status=status,
        total_recipients=1,
    )
    sess.add(job)
    sess.flush()
    rec = RecipientMessage(
        job_id=job.id,
        phone_number="6281234567890",
        normalized_message="hi",
        send_at=None,
        status=rstatus,
        idempotency_key=f"k-{uuid.uuid4()}",
    )
    sess.add(rec)
    sess.flush()
    return job, rec


def test_kill_switch_blocks_before_reserve(db_session):
    """Kill switch ON → recipient must stay `queued`, never `sending`."""
    sess, s, factory = db_session
    # Seed AppConfig kill_switch_enabled=true
    sess.add(AppConfig(config_key="kill_switch_enabled", config_value="true"))
    sess.commit()

    job, rec = _make_job_and_recipient(sess)
    sess.commit()

    from src.services.guard import BatteryCounter

    guard = SendingGuard(s, factory)
    battery = BatteryCounter(cooldown_threshold=5, cooldown_seconds=60)
    worker = Worker(s, _stub_client(), guard, battery)
    # Mark kill switch on the worker
    worker.set_kill_switch(True)

    worker._process_one(sess, rec)
    sess.commit()

    # Recipient must NOT have been reserved → still `queued`.
    assert rec.status == "queued", f"expected queued, got {rec.status}"


def test_working_hours_db_disabled_when_outside_window(db_session):
    """WH enabled in DB, current UTC time outside window → no reserve."""
    sess, s, factory = db_session
    sess.add(AppConfig(config_key="working_hours_enabled", config_value="true"))
    # start/end are read from Settings (fixture has 23:00-23:59).
    sess.commit()

    job, rec = _make_job_and_recipient(sess)
    sess.commit()

    from src.services.guard import BatteryCounter

    guard = SendingGuard(s, factory)
    assert guard.working_hours_enabled is True
    battery = BatteryCounter(cooldown_threshold=5, cooldown_seconds=60)
    worker = Worker(s, _stub_client(), guard, battery)

    # Force now to a known-outside-window moment.
    from src.scheduler import worker as worker_mod

    forced = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)  # 12:00 UTC = 19:00 WIB
    original_utcnow = worker_mod.utcnow
    worker_mod.utcnow = lambda: forced
    try:
        worker._process_one(sess, rec)
    finally:
        worker_mod.utcnow = original_utcnow
    sess.commit()

    assert rec.status == "queued", f"expected queued, got {rec.status}"


def test_working_hours_db_enabled_inside_window_sends(db_session):
    """WH enabled in DB, current time inside window → reserve + status queued→sending→sent."""
    import src.repositories.database as db_mod

    # Re-create Settings with full-day window so 12:00 WIB is inside.
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    if db_mod._engine is not None:
        try:
            db_mod._engine.dispose()
        except Exception:
            pass
    db_mod._engine = None
    db_mod._session_factory = None
    s = Settings(
        database_url=f"sqlite:///{path}",
        openwa_base_url="http://127.0.0.1:9999",
        openwa_api_token="test",
        openwa_session_id="test-session",
        app_timezone="Asia/Jakarta",
        working_hours_enabled=False,
        working_hours_start="00:00",
        working_hours_end="23:59",
        working_days="mon,tue,wed,thu,fri,sat,sun",
        scheduler_poll_seconds=1,
        max_retries=0,
        retry_backoff_seconds=0,
        min_delay_seconds=0,
        max_delay_seconds=0,
    )
    init_db(s)
    factory = get_session_factory(s)
    sess = factory()
    try:
        sess.add(AppConfig(config_key="working_hours_enabled", config_value="true"))
        # start/end are read from Settings (not DB) in current code path.
        sess.commit()

        job, rec = _make_job_and_recipient(sess)
        sess.commit()

        from src.services.guard import BatteryCounter

        guard = SendingGuard(s, factory)
        battery = BatteryCounter(cooldown_threshold=5, cooldown_seconds=60)
        worker = Worker(s, _stub_client(), guard, battery)

        from src.scheduler import worker as worker_mod

        forced = datetime(2030, 1, 1, 5, 0, 0, tzinfo=timezone.utc)  # 12:00 WIB
        original_utcnow = worker_mod.utcnow
        worker_mod.utcnow = lambda: forced
        try:
            worker._process_one(sess, rec)
        finally:
            worker_mod.utcnow = original_utcnow
        sess.commit()

        # Stub returns success → status should be `sent`.
        assert rec.status == "sent", f"expected sent, got {rec.status}"
    finally:
        sess.close()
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


def test_due_recipients_excludes_paused_jobs(db_session):
    """Defense in depth: a paused job's recipients must not appear in `due_recipients`."""
    from src.repositories.repositories import RecipientRepository

    sess, s, factory = db_session
    job_paused, rec_paused = _make_job_and_recipient(
        sess, status=JobStatus.PAUSED.value, rstatus="queued"
    )
    job_active, rec_active = _make_job_and_recipient(
        sess, status=JobStatus.QUEUED.value, rstatus="queued"
    )
    sess.commit()

    due = RecipientRepository(sess).due_recipients(utcnow(), 10)
    due_ids = {r.id for r in due}
    assert rec_active.id in due_ids
    assert rec_paused.id not in due_ids, "paused job recipient leaked into due list"


def test_resume_job_defers_outside_wh(db_session):
    """Resume outside Working Hours must NOT mark recipient as queued (would
    bypass guard). Instead, send_at is pushed to next working window and
    status stays `scheduled`."""
    from src.services.job_service import JobService

    sess, s, factory = db_session
    # WH enabled in DB, narrow window 23:00-23:59 (fixture already has these
    # in Settings). Seed DB so SendingGuard hot-reload picks it up.
    sess.add(AppConfig(config_key="working_hours_enabled", config_value="true"))
    sess.commit()

    # Verify the hot-reload works in this test setup.
    from src.services.guard import SendingGuard

    guard_probe = SendingGuard(s, factory)
    assert guard_probe.working_hours_enabled is True, "WH hot-reload broken"

    # Job is currently paused; recipient is paused too.
    job = Job(
        job_uuid=str(uuid.uuid4()),
        name="Resume guard test",
        status=JobStatus.PAUSED.value,
        total_recipients=1,
    )
    sess.add(job)
    sess.flush()
    rec = RecipientMessage(
        job_id=job.id,
        phone_number="6281234567890",
        normalized_message="hi",
        send_at=None,
        status=RecipientStatus.PAUSED.value,
        idempotency_key=f"k-{uuid.uuid4()}",
    )
    sess.add(rec)
    sess.commit()

    # Force now to 19:00 WIB (12:00 UTC) so we're outside the 23:00-23:59 window.
    from src.scheduler import worker as worker_mod
    from src.services import job_service as js_mod

    forced = datetime(2026, 9, 2, 12, 0, 0, tzinfo=timezone.utc)
    orig_utcnow_w = worker_mod.utcnow
    orig_utcnow_js = js_mod.utcnow
    worker_mod.utcnow = lambda: forced
    js_mod.utcnow = lambda: forced

    try:
        JobService(sess, s).resume_job(job)
    finally:
        worker_mod.utcnow = orig_utcnow_w
        js_mod.utcnow = orig_utcnow_js
    sess.commit()
    sess.refresh(rec)
    sess.refresh(job)

    # Recipient must stay in scheduled (deferred) and send_at must be moved forward.
    assert rec.status == "scheduled", f"expected scheduled, got {rec.status}"
    assert rec.send_at is not None, "send_at must be set to next working window"
    # SQLite returns naive datetime; compare in UTC-naive space.
    forced_naive = forced.replace(tzinfo=None)
    assert rec.send_at > forced_naive, (
        f"send_at {rec.send_at} must be after current forced time {forced_naive}"
    )
    # Job status back to queued
    assert job.status == "queued"


def test_guard_status_reports_off_hours_with_next_window(db_session):
    """The UI helper `guard_status()` must report:
      - wh_on / wh_start / wh_end from AppConfig DB
      - now_local: tz-aware datetime in Asia/Jakarta
      - reason in {ok, off_hours, kill_switch}
      - if off_hours: next_window_local is tz-aware and in Asia/Jakarta

    Used by the OFF Time badge + Resume-disabled logic on the Jobs page.
    """
    import zoneinfo

    sess, s, factory = db_session
    # WH enabled, narrow window 23:00-23:59.
    sess.add(AppConfig(config_key="working_hours_enabled", config_value="true"))
    sess.add(AppConfig(config_key="working_hours_start", config_value="23:00"))
    sess.add(AppConfig(config_key="working_hours_end", config_value="23:59"))
    sess.commit()

    from src.ui.common import guard_status

    gs = guard_status()

    assert gs["wh_on"] is True
    assert gs["ks_on"] is False
    assert gs["wh_start"] == "23:00"
    assert gs["wh_end"] == "23:59"
    assert gs["now_local"] is not None
    assert gs["now_local"].tzinfo is not None
    tz_jakarta = zoneinfo.ZoneInfo(s.app_timezone)
    assert gs["now_local"].tzinfo == tz_jakarta
    assert gs["reason"] in ("ok", "off_hours", "kill_switch")
    assert isinstance(gs["off_time"], bool)
    if gs["reason"] == "off_hours":
        assert gs["next_window_local"] is not None
        assert gs["next_window_local"].tzinfo == tz_jakarta


def test_guard_status_reports_kill_switch(db_session):
    """When kill_switch_enabled is true, guard_status() must report
    reason='kill_switch' and off_time=True regardless of WH."""
    sess, s, factory = db_session
    sess.add(AppConfig(config_key="kill_switch_enabled", config_value="true"))
    sess.commit()
    from src.ui.common import guard_status

    gs = guard_status()
    assert gs["ks_on"] is True
    assert gs["off_time"] is True
    assert gs["reason"] == "kill_switch"


def test_guard_status_handles_empty_db_gracefully():
    """With an empty app_config table (fresh project), guard_status() must
    not raise and must return safe defaults (off_time=False, reason='ok')."""
    import os
    import tempfile

    import src.repositories.database as db_mod

    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    orig_engine = db_mod._engine
    orig_factory = db_mod._session_factory
    try:
        from src.config.settings import Settings as _S

        _S(database_url=f"sqlite:///{path}")
        db_mod._engine = None
        db_mod._session_factory = None
        from src.ui.common import guard_status

        gs = guard_status()
        assert gs["off_time"] is False
        assert gs["reason"] == "ok"
    finally:
        if db_mod._engine is not None:
            try:
                db_mod._engine.dispose()
            except Exception:
                pass
        db_mod._engine = orig_engine
        db_mod._session_factory = orig_factory
        try:
            os.unlink(path)
        except OSError:
            pass
