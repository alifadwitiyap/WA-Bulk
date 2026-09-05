"""Regression: resume_job on a paused job with naive send_at in DB.

Bug (2026-09-05): user clicked Resume on a paused job and nothing happened.
Root cause: ``recipient_messages.send_at`` is stored without tz info in the
DB, but ``utcnow()`` returns a tz-aware datetime. The comparison
``r.send_at <= now`` in JobService.resume_job raises TypeError, the whole
resume transaction rolls back, and the user sees no UI change.

This test seeds a job in paused status, a recipient in paused status with
``send_at=None``, forces ``now`` via monkey-patch, and asserts the resume
succeeds: job status flips to queued, recipient becomes queued or scheduled
(per WH state), and no TypeError is raised.
"""
from __future__ import annotations

import sys
import uuid as _uuid
from datetime import datetime, timezone

import pytest


@pytest.fixture
def job_db(monkeypatch, tmp_path):
    """Fresh SQLite DB with WH off so recipient goes straight to queued."""
    db_path = tmp_path / "wa_resume.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    from src.config.settings import Settings
    from src.repositories.database import init_db, get_session_factory
    settings = Settings(database_url=db_url)
    init_db(settings)
    yield db_path


def test_resume_job_handles_naive_send_at(job_db, monkeypatch):
    """resume_job must not crash when send_at is naive (legacy DB rows)."""
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    from src.domain.enums import JobStatus, RecipientStatus
    from src.domain.models import Job, RecipientMessage
    from src.services.job_service import JobService

    db_url = f"sqlite:///{job_db}"
    settings = Settings(database_url=db_url)
    factory = get_session_factory(settings)

    # Seed a paused job + paused recipient with a NAIVE send_at (the actual
    # bug trigger: send_at is not None so the comparison runs).
    sess = factory()
    try:
        job = Job(
            job_uuid=str(_uuid.uuid4()),
            name="resume bug repro",
            status=JobStatus.PAUSED.value,
            total_recipients=1,
        )
        sess.add(job)
        sess.flush()
        # Naive datetime (no tzinfo) — the column was stored without tz.
        naive_dt = datetime(2026, 9, 5, 17, 0, 0)
        rec = RecipientMessage(
            job_id=job.id,
            phone_number="+6281234567890",
            normalized_message="hi",
            send_at=naive_dt,
            status=RecipientStatus.PAUSED.value,
            idempotency_key=f"k-{_uuid.uuid4()}",
        )
        sess.add(rec)
        sess.commit()
        job_id = job.id
        rec_id = rec.id
    finally:
        sess.close()

    # Force now to a tz-aware datetime (this is what utcnow() returns).
    forced = datetime(2026, 9, 5, 20, 0, 0, tzinfo=timezone.utc)
    from src.services import job_service as js_mod
    orig = js_mod.utcnow
    js_mod.utcnow = lambda: forced
    try:
        sess = factory()
        try:
            job = sess.get(Job, job_id)
            JobService(sess, settings).resume_job(job)
            sess.commit()
        finally:
            sess.close()
    finally:
        js_mod.utcnow = orig

    # Re-open session to verify.
    sess = factory()
    try:
        sess.expire_all()
        job = sess.get(Job, job_id)
        rec = sess.get(RecipientMessage, rec_id)
        # Job must have flipped to queued (WH disabled in this fixture).
        assert job.status == JobStatus.QUEUED.value, (
            f"BUG: job still {job.status!r} after resume (expected 'queued')"
        )
        # Recipient must have left paused ( WH off → queued ).
        assert rec.status != RecipientStatus.PAUSED.value, (
            f"BUG: recipient still paused after resume"
        )
    finally:
        sess.close()