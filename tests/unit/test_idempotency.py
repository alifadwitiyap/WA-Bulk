"""Idempotency helper tests (E2.T4, Section 9)."""
from datetime import datetime, timezone

from src.utils.idempotency import generate_idempotency_key, is_terminal_status


def test_deterministic_key():
    a = generate_idempotency_key("job1", "62812", "hi", None)
    b = generate_idempotency_key("job1", "62812", "hi", None)
    assert a == b


def test_different_message_changes_key():
    a = generate_idempotency_key("job1", "62812", "hi", None)
    b = generate_idempotency_key("job1", "62812", "hello", None)
    assert a != b


def test_different_send_at_changes_key():
    a = generate_idempotency_key("job1", "62812", "hi", None)
    b = generate_idempotency_key(
        "job1", "62812", "hi", datetime(2026, 1, 1, tzinfo=timezone.utc)
    )
    assert a != b


def test_different_job_changes_key():
    a = generate_idempotency_key("job1", "62812", "hi", None)
    b = generate_idempotency_key("job2", "62812", "hi", None)
    assert a != b


def test_terminal_statuses():
    assert is_terminal_status("sent")
    assert is_terminal_status("failed")
    assert not is_terminal_status("queued")
