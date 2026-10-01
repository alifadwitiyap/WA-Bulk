"""Regression tests for the due_recipients hot-path rewrite.

Pins both correctness (identical result set to the documented semantics) and
the pathological ordering case where paused jobs own the lowest recipient ids —
the exact scenario that makes a naive LIMIT-before-filter rewrite under-deliver.
"""
from __future__ import annotations

import uuid

from src.domain.models import Job, RecipientMessage, utcnow
from src.repositories.repositories import RecipientRepository


def _mk(sess, job_status, rstatus, n, name):
    job = Job(job_uuid=str(uuid.uuid4()), name=name, status=job_status, total_recipients=n)
    sess.add(job)
    sess.flush()
    recs = []
    for _ in range(n):
        recs.append(RecipientMessage(
            job_id=job.id, phone_number=f"6281{uuid.uuid4().int % 10**9:09d}",
            normalized_message="hi", status=rstatus,
            idempotency_key=f"k-{uuid.uuid4().hex}"))
    sess.add_all(recs)
    sess.flush()
    return job, recs


def test_due_recipients_skips_paused_even_when_lowest_ids(db_session):
    """Paused jobs with the LOWEST ids must not shadow active recipients.

    A rewrite that applies LIMIT before the job-status filter returns 0 rows
    here; the correct query returns the active ones.
    """
    _jp, _rp = _mk(db_session, "paused", "queued", 30, "paused-first")
    _ja, ra = _mk(db_session, "queued", "queued", 5, "active-after")
    db_session.commit()

    due = RecipientRepository(db_session).due_recipients(utcnow(), 10)
    ids = {r.id for r in due}
    assert ids == {r.id for r in ra}
    assert all(r.status == "queued" for r in due)


def test_due_recipients_respects_batch_limit_and_order(db_session):
    """Top-N by (send_at, id) with send_at NULL first."""
    _j, recs = _mk(db_session, "queued", "queued", 20, "order")
    db_session.commit()

    due = RecipientRepository(db_session).due_recipients(utcnow(), 7)
    assert len(due) == 7
    # ordered by (send_at NULLS FIRST, id ASC) — all send_at are NULL here
    assert [r.id for r in due] == sorted(r.id for r in recs)[:7]


def test_due_recipients_includes_scheduled_and_queued(db_session):
    """Both statuses are eligible; a paused job is not."""
    _j1, q = _mk(db_session, "queued", "queued", 3, "q")
    _j2, s = _mk(db_session, "queued", "scheduled", 2, "s")
    _j3, _p = _mk(db_session, "paused", "queued", 4, "p")
    db_session.commit()

    ids = {r.id for r in RecipientRepository(db_session).due_recipients(utcnow(), 50)}
    assert ids == {r.id for r in q} | {r.id for r in s}


def test_due_recipients_excludes_future_send_at(db_session):
    """A scheduled recipient whose send_at is in the future is not due yet."""
    from datetime import timedelta

    _j, recs = _mk(db_session, "queued", "scheduled", 2, "future")
    recs[0].send_at = utcnow() + timedelta(hours=2)
    recs[1].send_at = utcnow() - timedelta(hours=1)
    db_session.commit()

    ids = {r.id for r in RecipientRepository(db_session).due_recipients(utcnow(), 50)}
    assert recs[1].id in ids
    assert recs[0].id not in ids
