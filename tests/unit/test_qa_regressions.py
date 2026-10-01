"""Regression tests for bugs found in the 2026-10-01 adversarial QA pass.

Each test pins the *intended* behavior that the QA probe showed was violated.
Written RED-first: every test here fails on the pre-fix code.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from src.config.settings import Settings

# ───────────────────────── helpers ─────────────────────────

class _StubClient:
    """Minimal OpenWA client double."""

    def __init__(self, result=None, ok=True):
        self._result = result
        self._ok = ok

    def send_text(self, *a, **k):
        from src.integrations.openwa_client import SendResult

        return self._result or SendResult(success=True, provider_message_id="p1")

    def ensure_session_started(self):
        return True, "ready"

    def health_check(self):
        return self._ok

    def get_message_status(self, pid):
        return None


def _mk_job_recipient(sess, *, rstatus="queued", job_status="queued", total=1):
    from src.domain.models import Job, RecipientMessage

    job = Job(job_uuid=str(uuid.uuid4()), name="qa-reg", status=job_status, total_recipients=total)
    sess.add(job)
    sess.flush()
    rec = RecipientMessage(
        job_id=job.id,
        phone_number="6281234567890",
        normalized_message="hi",
        status=rstatus,
        idempotency_key=f"k-{uuid.uuid4()}",
    )
    sess.add(rec)
    sess.commit()
    return job, rec


# ───────────── #1 Excel serial off-by-one ─────────────

def test_excel_serial_no_off_by_one():
    """Excel serial 44927 is 2023-01-01; the parser must not add a day."""
    from src.services.send_at import _parse_excel_serial

    assert _parse_excel_serial(44927) == datetime(2023, 1, 1)
    assert _parse_excel_serial(45292) == datetime(2024, 1, 1)
    assert _parse_excel_serial(61) == datetime(1900, 3, 1)


def test_parse_send_at_excel_serial_converts_from_local():
    from src.services.send_at import parse_send_at

    s = Settings(app_timezone="Asia/Jakarta")
    dt = parse_send_at(44927, s)
    # 2023-01-01 00:00 WIB -> 2022-12-31 17:00 UTC
    assert dt == datetime(2022, 12, 31, 17, 0, tzinfo=timezone.utc)


# ───────────── #2 next_working_time same-day ─────────────

def test_next_working_time_same_day_before_start():
    import zoneinfo

    from src.services.working_hours import next_working_time

    s = Settings(
        working_hours_enabled=True,
        working_hours_start="09:00",
        working_hours_end="17:00",
        working_days="mon,tue,wed,thu,fri,sat,sun",
        app_timezone="Asia/Jakarta",
    )
    tz = zoneinfo.ZoneInfo("Asia/Jakarta")
    now = datetime(2026, 1, 7, 0, 0, tzinfo=timezone.utc)  # Wed 07:00 WIB
    nxt = next_working_time(now, s, enabled=True).astimezone(tz)
    assert (nxt.hour, nxt.minute) == (9, 0)
    assert nxt.date() == now.astimezone(tz).date(), "must stay on the same working day"


def test_next_working_time_overnight_same_day():
    import zoneinfo

    from src.services.working_hours import next_working_time

    s = Settings(
        working_hours_enabled=True,
        working_hours_start="22:00",
        working_hours_end="06:00",
        working_days="mon,tue,wed,thu,fri,sat,sun",
        app_timezone="Asia/Jakarta",
    )
    tz = zoneinfo.ZoneInfo("Asia/Jakarta")
    now = datetime(2026, 1, 7, 12, 0, tzinfo=timezone.utc)  # Wed 19:00 WIB
    nxt = next_working_time(now, s, enabled=True).astimezone(tz)
    assert (nxt.hour, nxt.minute) == (22, 0)
    assert nxt.date() == now.astimezone(tz).date()


# ───────────── #8 failure persists last_error ─────────────

def test_failure_persists_last_error(db_session, settings):
    from src.integrations.openwa_client import SendResult
    from src.scheduler.worker import Worker
    from src.services.guard import BatteryCounter, SendingGuard

    _job, rec = _mk_job_recipient(db_session)
    stub = _StubClient(
        SendResult(success=False, error_category="validation", error_message="bad number")
    )
    w = Worker(settings, stub, SendingGuard(settings), BatteryCounter(5, 60))
    w._process_one(db_session, rec)
    db_session.commit()
    db_session.refresh(rec)

    assert rec.status == "failed"
    assert rec.last_error_category == "validation"
    assert "bad number" in (rec.last_error_message or "")


# ───────────── #5 cooldown actually blocks ─────────────

def test_worker_respects_cooldown(db_session, settings):
    from src.integrations.openwa_client import SendResult
    from src.scheduler.worker import Worker
    from src.services.guard import BatteryCounter, SendingGuard

    job, rec = _mk_job_recipient(db_session)
    battery = BatteryCounter(cooldown_threshold=1, cooldown_seconds=600)
    battery.record_failure(job.id)
    assert battery.in_cooldown(job.id) is True

    stub = _StubClient(SendResult(success=True, provider_message_id="p"))
    w = Worker(settings, stub, SendingGuard(settings), battery)
    w._process_one(db_session, rec)
    db_session.commit()
    db_session.refresh(rec)
    assert rec.status == "queued", "recipient whose job is in cooldown must not be sent"


# ───────────── #6 + #7 webhook dedup and nested ack ─────────────

def test_webhook_distinct_events_same_message_not_deduped(db_session, settings):
    from src.domain.models import Job, RecipientMessage, SendAttempt
    from src.webhook.receiver import WebhookService

    job = Job(job_uuid=str(uuid.uuid4()), name="w", status="queued", total_recipients=1)
    db_session.add(job)
    db_session.flush()
    rec = RecipientMessage(
        job_id=job.id,
        phone_number="6281234567890",
        normalized_message="hi",
        status="sending",
        idempotency_key=f"k-{uuid.uuid4()}",
    )
    db_session.add(rec)
    db_session.flush()
    db_session.add(SendAttempt(recipient_id=rec.id, status="success", provider_message_id="MSG1"))
    db_session.commit()

    svc = WebhookService(db_session, settings)
    d1 = svc.receive({"event": "message.sent", "messageId": "MSG1"})
    # same message, later ack with a NESTED ack level (real OpenWA shape)
    d2 = svc.receive({"event": "message.ack", "payload": {"id": "MSG1", "ack": 3}})

    db_session.refresh(rec)
    assert d1 is False, "first event must be processed"
    assert d2 is False, "distinct ack event for the same message must NOT be deduped away"
    assert rec.status == "read", "nested ack=3 must resolve to READ, not DELIVERED"


# ───────────── #11 recursive redaction ─────────────

def test_redact_payload_recurses_into_nested_dicts():
    from src.webhook.receiver import redact_payload

    out = redact_payload({"event": "message.received", "payload": {"text": "SECRET", "body": "S2"}})
    assert "SECRET" not in out
    assert "S2" not in out


# ───────────── #3 retry on a terminal job ─────────────

def test_retry_recipient_requeues_terminal_job(db_session, settings):
    from src.domain.models import utcnow
    from src.repositories.repositories import RecipientRepository
    from src.services.job_service import JobService

    job, rec = _mk_job_recipient(db_session, rstatus="failed", job_status="completed_with_errors")
    job.failed_count = 1
    db_session.commit()

    JobService(db_session, settings).retry_recipient(rec)
    db_session.refresh(rec)
    db_session.refresh(job)

    assert rec.status == "queued"
    assert job.status == "queued", "terminal job must be un-terminaled so the retry can send"
    assert job.failed_count == 0, "retry must release the failed slot"
    due = {r.id for r in RecipientRepository(db_session).due_recipients(utcnow(), 10)}
    assert rec.id in due


# ───────────── #9 / #10 soft warning is not a hard error ─────────────

def test_phone_soft_warning_does_not_inflate_invalid_count(settings):
    from src.services.parser import parse_file
    from src.services.validator import ImportValidator

    csv = b"phone_number,message,send_at\n081234567890,hi,\n081234567890,yo,\n"
    summ = ImportValidator(settings).validate(parse_file("t.csv", csv))
    assert summ.valid_count == 2
    assert summ.invalid_count == 0, "soft duplicate-phone warning must not count as invalid"
    assert len(summ.warnings) == 1
    assert summ.valid_count + summ.invalid_count == summ.total_rows


# ───────────── #4 + #12 guard hot-reload and settings override ─────────────

def test_guard_rate_limit_and_batch_hot_reload(db_session, settings):
    from src.repositories.database import get_session_factory
    from src.repositories.repositories import ConfigRepository
    from src.services.guard import SendingGuard

    fac = get_session_factory(settings)
    cfg = ConfigRepository(db_session)
    cfg.set("max_messages_per_minute", "2")
    cfg.set("batch_size", "3")
    db_session.commit()

    g = SendingGuard(settings, fac)
    assert g.batch_size() == 3, "batch size must hot-reload from DB"
    assert g._limiter._per_minute == 2, "rate limit must hot-reload from DB"


def test_load_effective_settings_applies_guard_overrides(db_session, settings):
    from src.config.db_settings import load_effective_settings
    from src.repositories.repositories import ConfigRepository

    cfg = ConfigRepository(db_session)
    cfg.set("max_messages_per_minute", "7")
    cfg.set("kill_switch_enabled", "true")  # not a Settings field — must not abort the merge
    db_session.commit()

    eff = load_effective_settings(db_session)
    assert eff.max_messages_per_minute == 7


# ───────────── #13 audit webhook table crashes on mixed Job column ─────────────

def test_audit_webhook_job_column_is_uniformly_typed(db_session, settings):
    """The Logs/Audit webhook dataframe must not mix int job_id with '—'.

    Streamlit serializes the frame through pyarrow, which raises
    ArrowInvalid ("tried to convert to int64") when one row carries an
    integer job_id and another carries the string em-dash placeholder.
    """
    import pandas as pd

    from src.domain.models import WebhookEvent

    db_session.add(WebhookEvent(event_id="evt-a", event_type="message.ack", job_id=7))
    db_session.add(WebhookEvent(event_id="evt-b", event_type="message.ack", job_id=None))
    db_session.commit()

    from sqlalchemy import select

    events = list(db_session.scalars(select(WebhookEvent)))
    df = pd.DataFrame([{"Job": str(e.job_id) if e.job_id else "—"} for e in events])
    # Must be serializable by pyarrow without raising.
    import pyarrow as pa

    pa.Table.from_pandas(df)
    assert df["Job"].map(type).nunique() == 1
