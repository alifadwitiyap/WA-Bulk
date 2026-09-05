"""End-to-end dummy send test for working-hours enforcement.

Bug (2026-09-05): user reported messages sent outside WH window.

This test seeds a real DB with a due recipient, sets WH enabled with a
window that excludes the current time, instantiates a Worker with a
sentinel OpenWA client (so we never hit the real network), calls
run_once, and asserts:

  1. client.send_text was NEVER called
  2. recipient row stayed in 'queued' status (worker did not advance it)
  3. The worker logged the guard-break reason

Inverse case: WH disabled → send_text IS called once.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def dummy_db(monkeypatch, tmp_path):
    """Build an isolated SQLite DB with WH 00:00-07:00 enabled."""
    db_path = tmp_path / "wa_dummy.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    # Use app's own init_db to create the schema (no drift).
    from src.config.settings import Settings
    from src.repositories.database import init_db
    settings = Settings(database_url=db_url)
    init_db(settings)

    # Seed WH + ks config.
    from src.repositories.database import get_session_factory
    factory = get_session_factory(settings)
    sess = factory()
    try:
        from src.repositories.repositories import ConfigRepository
        cfg = ConfigRepository(sess)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        # Wipe any default WH/ks first to start clean.
        for k in ("working_hours_enabled", "working_hours_start", "working_hours_end",
                  "working_days", "kill_switch_enabled"):
            existing = cfg.get(k)
            if existing is not None:
                sess.delete(existing)
        sess.commit()
        for k, v in (
            ("working_hours_enabled", "true"),
            ("working_hours_start", "00:00"),
            ("working_hours_end", "07:00"),
            ("working_days", "mon,tue,wed,thu,fri,sat,sun"),
            ("kill_switch_enabled", "false"),
        ):
            cfg.set(k, v)
        sess.commit()
    finally:
        sess.close()

    yield db_path


def _build_session_factory(db_path):
    db_url = f"sqlite:///{db_path}"
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    settings = Settings(database_url=db_url)
    return get_session_factory(settings), settings


def _seed_one_due(db_path):
    """Insert one job + one queued recipient whose send_at is past now."""
    db_url = f"sqlite:///{db_path}"
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    from src.domain.models import Job, RecipientMessage, utcnow
    from src.domain.enums import JobStatus, RecipientStatus

    settings = Settings(database_url=db_url)
    factory = get_session_factory(settings)
    sess = factory()
    try:
        # Build Job model directly
        import uuid as _uuid
        job = Job(
            job_uuid=str(_uuid.uuid4()),
            name="dummy",
            status=JobStatus.QUEUED.value,
            total_recipients=1,
            sent_count=0,
            failed_count=0,
            invalid_count=0,
            consecutive_failures=0,
        )
        sess.add(job)
        sess.flush()
        recip = RecipientMessage(
            job_id=job.id,
            phone_number="+6281100000001",
            normalized_message="hi from dummy test",
            send_at=utcnow(),
            status=RecipientStatus.QUEUED.value,
            idempotency_key=f"dummy-{_uuid.uuid4()}",
            attempt_count=0,
        )
        sess.add(recip)
        sess.commit()
        return job.id
    finally:
        sess.close()


def _read_recipient_status(db_path, job_id):
    db_url = f"sqlite:///{db_path}"
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    factory = get_session_factory(Settings(database_url=db_url))
    sess = factory()
    try:
        row = sess.execute(
            __import__("sqlalchemy").text(
                "SELECT status, attempt_count FROM recipient_messages WHERE job_id=:jid"
            ),
            {"jid": job_id},
        ).fetchone()
        return row
    finally:
        sess.close()


def test_dummy_send_blocked_outside_wh(dummy_db, caplog):
    """Worker must NOT call send_text or advance recipient when outside WH.

    Pre-condition: WH 00:00-07:00, current time is well past 07:00 JKT (the
    test runs at the current UTC time, which is 20:xx JKT in the dev env).
    """
    job_id = _seed_one_due(dummy_db)
    factory, settings = _build_session_factory(dummy_db)

    # Sentinel OpenWA client — send_text is a MagicMock so we can assert.
    client = MagicMock()
    client.send_text = MagicMock(return_value=SimpleNamespace(
        success=True, provider_message_id="x", error_category=None,
        error_message=None, raw_response=None,
    ))

    from src.services.guard import BatteryCounter, SendingGuard
    from src.scheduler.worker import Worker

    guard = SendingGuard(settings, session_factory=factory)
    battery = BatteryCounter(5, 300)

    caplog.set_level(logging.INFO, logger="src.scheduler.worker")

    worker = Worker(
        settings=settings,
        client=client,
        guard=guard,
        battery=battery,
        session_factory=factory,
    )

    sess = factory()
    try:
        summary = worker.run_once(sess)
    finally:
        sess.close()

    # Assertion 1: send_text never called.
    assert client.send_text.call_count == 0, (
        f"BUG: send_text called {client.send_text.call_count} times despite "
        "outside working hours. Worker is leaking past the guard."
    )

    # Assertion 2: recipient still queued, attempt_count == 0.
    row = _read_recipient_status(dummy_db, job_id)
    assert row is not None, "recipient row should still exist"
    status, attempt_count = row
    assert status == "queued", f"Recipient should be queued, got {status!r}"
    assert attempt_count == 0, f"attempt_count should be 0, got {attempt_count}"

    # Assertion 3: guard break log line was emitted.
    log_text = caplog.text
    assert "outside window" in log_text or "run_once break" in log_text, (
        f"Expected guard break log line, got: {log_text!r}"
    )


def test_dummy_send_allowed_inside_wh_with_wh_disabled(dummy_db):
    """Sanity: when WH disabled, send_text IS called once."""
    # Disable WH at the DB level.
    db_url = f"sqlite:///{dummy_db}"
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    from src.repositories.repositories import ConfigRepository
    factory = get_session_factory(Settings(database_url=db_url))
    sess = factory()
    try:
        cfg = ConfigRepository(sess)
        cfg.set("working_hours_enabled", "false")
        sess.commit()
    finally:
        sess.close()

    job_id = _seed_one_due(dummy_db)
    factory, settings = _build_session_factory(dummy_db)

    client = MagicMock()
    client.send_text = MagicMock(return_value=SimpleNamespace(
        success=True, provider_message_id="ok", error_category=None,
        error_message=None, raw_response=None,
    ))

    from src.services.guard import BatteryCounter, SendingGuard
    from src.scheduler.worker import Worker

    guard = SendingGuard(settings, session_factory=factory)
    battery = BatteryCounter(5, 300)

    worker = Worker(
        settings=settings,
        client=client,
        guard=guard,
        battery=battery,
        session_factory=factory,
    )

    sess = factory()
    try:
        worker.run_once(sess)
    finally:
        sess.close()

    # When WH disabled, send_text should be called once.
    assert client.send_text.call_count == 1, (
        f"With WH disabled, send_text should be called once, got {client.send_text.call_count}"
    )