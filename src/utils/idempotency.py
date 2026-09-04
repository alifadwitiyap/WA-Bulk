"""Idempotency & concurrency helpers per Project.md Section 9.

Why: restart safety — a worker must not double-send a recipient after a crash,
timeout, or late webhook. Idempotency keys are stable per (job, phone, message, send_at).
"""
from __future__ import annotations

import hashlib
from datetime import datetime

from src.domain.enums import TERMINAL_RECIPIENT_STATUSES


def generate_idempotency_key(
    job_uuid: str,
    phone_number: str,
    normalized_message: str,
    send_at: datetime | None,
) -> str:
    """Produce a stable, deterministic idempotency key.

    The same logical recipient/message/timing within a job always maps to the
    same key, so re-importing identical data does not create a duplicate.
    """
    send_at_str = send_at.isoformat() if send_at is not None else ""
    raw = "\x1f".join([job_uuid, phone_number, normalized_message, send_at_str])
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"idem_{digest[:40]}"


def is_terminal_status(status: str) -> bool:
    """True if a recipient status will never transition again automatically."""
    return status in {s.value for s in TERMINAL_RECIPIENT_STATUSES}
