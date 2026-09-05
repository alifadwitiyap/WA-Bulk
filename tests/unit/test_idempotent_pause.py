"""Regression: pause_job and resume_job must be idempotent.

Bug (Issue #8, 2026-09-05): clicking Pause on an already-paused job
created duplicate `pause_job` audit rows 2 seconds apart, polluting
the audit log. Resume had the same issue: clicking Resume on a
queued-but-already-running job wrote a fresh `resume_job` event each time.

These tests seed a job in the relevant state, call the service twice,
and assert the second call is a no-op (no extra audit row, no DB churn).
"""
from __future__ import annotations

import uuid as _uuid
from datetime import datetime, timezone

import pytest


@pytest.fixture
def job_db(monkeypatch, tmp_path):
    db_path = tmp_path / "wa_idem.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    from src.config.settings import Settings
    from src.repositories.database import init_db, get_session_factory
    settings = Settings(database_url=db_url)
    init_db(settings)
    yield db_path


def _seed_queued_job_with_recipients(db_path, count=2):
    """Seed a queued job with `count` queued recipients."""
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    from src.domain.enums import JobStatus, RecipientStatus
    from src.domain.models import Job, RecipientMessage

    db_url = f"sqlite:///{db_path}"
    settings = Settings(database_url=db_url)
    factory = get_session_factory(settings)
    sess = factory()
    try:
        job = Job(
            job_uuid=str(_uuid.uuid4()),
            name="idempotent test",
            status=JobStatus.QUEUED.value,
            total_recipients=count,
        )
        sess.add(job)
        sess.flush()
        recips = []
        for i in range(count):
            r = RecipientMessage(
                job_id=job.id,
                phone_number=f"+62812345678{i:02d}",
                normalized_message=f"msg-{i}",
                status=RecipientStatus.QUEUED.value,
                idempotency_key=f"k-{_uuid.uuid4()}",
            )
            sess.add(r)
            recips.append(r)
        sess.commit()
        return job.id, [r.id for r in recips]
    finally:
        sess.close()


def test_pause_job_idempotent(job_db):
    """Issue #8: calling pause_job on an already-paused job is a no-op.

    No second `pause_job` audit entry is written.
    """
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    from src.repositories.repositories import AuditRepository, JobRepository
    from src.services.job_service import JobService

    job_id, _ = _seed_queued_job_with_recipients(str(job_db))
    db_url = f"sqlite:///{job_db}"
    settings = Settings(database_url=db_url)
    factory = get_session_factory(settings)

    sess1 = factory()
    try:
        job = JobRepository(sess1).get_by_id(job_id)
        JobService(sess1, settings).pause_job(job)
    finally:
        sess1.close()

    # Audit count after first pause
    sess2 = factory()
    try:
        audit_count_1 = len(AuditRepository(sess2).list(limit=100, action="pause_job"))
    finally:
        sess2.close()

    # Second pause — should be a no-op
    sess3 = factory()
    try:
        job = JobRepository(sess3).get_by_id(job_id)
        JobService(sess3, settings).pause_job(job)
    finally:
        sess3.close()

    sess4 = factory()
    try:
        audit_count_2 = len(AuditRepository(sess4).list(limit=100, action="pause_job"))
    finally:
        sess4.close()

    assert audit_count_1 == 1, f"expected 1 pause_job audit, got {audit_count_1}"
    assert audit_count_2 == 1, (
        f"expected idempotent pause (still 1 audit row), got {audit_count_2}. "
        f"Issue #8 regression: second pause created a duplicate audit entry."
    )


def test_pause_on_completed_is_noop(job_db):
    """Pause on a completed job is a no-op (terminal state)."""
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    from src.domain.enums import JobStatus
    from src.domain.models import Job
    from src.repositories.repositories import AuditRepository, JobRepository
    from src.services.job_service import JobService

    db_url = f"sqlite:///{job_db}"
    settings = Settings(database_url=db_url)
    factory = get_session_factory(settings)

    # Seed a completed job directly (skip the create flow)
    sess = factory()
    try:
        job = Job(
            job_uuid=str(_uuid.uuid4()),
            name="completed test",
            status=JobStatus.COMPLETED.value,
            total_recipients=0,
        )
        sess.add(job)
        sess.commit()
        job_id = job.id
    finally:
        sess.close()

    # Pause on completed — should be a no-op, not raise
    sess2 = factory()
    try:
        job = JobRepository(sess2).get_by_id(job_id)
        JobService(sess2, settings).pause_job(job)
        audit_count = len(AuditRepository(sess2).list(limit=100, action="pause_job"))
    finally:
        sess2.close()

    assert audit_count == 0, "pause on completed job must not create an audit row"


def test_resume_on_paused_logs_then_idempotent(job_db):
    """Resume on a paused job logs once. Second resume on the now-queued
    job is a no-op. This prevents the duplicate-audit-rows scenario from
    Issue #8.
    """
    from src.config.settings import Settings
    from src.repositories.database import get_session_factory
    from src.domain.enums import JobStatus, RecipientStatus
    from src.domain.models import Job, RecipientMessage
    from src.repositories.repositories import AuditRepository, JobRepository
    from src.services.job_service import JobService

    db_url = f"sqlite:///{job_db}"
    settings = Settings(database_url=db_url)
    factory = get_session_factory(settings)

    # Seed a paused job with paused recipients
    sess = factory()
    try:
        job = Job(
            job_uuid=str(_uuid.uuid4()),
            name="resume idempotency",
            status=JobStatus.PAUSED.value,
            total_recipients=1,
        )
        sess.add(job)
        sess.flush()
        rec = RecipientMessage(
            job_id=job.id,
            phone_number="+6281234567890",
            normalized_message="hi",
            status=RecipientStatus.PAUSED.value,
            idempotency_key=f"k-{_uuid.uuid4()}",
        )
        sess.add(rec)
        sess.commit()
        job_id = job.id
    finally:
        sess.close()

    # First resume: paused → queued, log written
    sess1 = factory()
    try:
        job = JobRepository(sess1).get_by_id(job_id)
        JobService(sess1, settings).resume_job(job)
    finally:
        sess1.close()

    sess2 = factory()
    try:
        audit_count_1 = len(AuditRepository(sess2).list(limit=100, action="resume_job"))
    finally:
        sess2.close()

    # Second resume: already queued + all active → no-op
    sess3 = factory()
    try:
        job = JobRepository(sess3).get_by_id(job_id)
        JobService(sess3, settings).resume_job(job)
    finally:
        sess3.close()

    sess4 = factory()
    try:
        audit_count_2 = len(AuditRepository(sess4).list(limit=100, action="resume_job"))
    finally:
        sess4.close()

    assert audit_count_1 == 1, f"first resume (paused→queued) should log, got {audit_count_1}"
    assert audit_count_2 == 1, (
        f"second resume on queued job should be no-op, got {audit_count_2}. "
        f"Issue #8 regression: duplicate resume_job audit rows."
    )
