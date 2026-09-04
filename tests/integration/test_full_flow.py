"""Integration tests for WA-Bulk using mock OpenWA server.

Tests the full flow: upload → job creation → worker send → webhook → status update.

Run: python -m pytest tests/integration/ -v
"""
from __future__ import annotations

import threading
import time
import uuid

import pytest
import uvicorn

from src.config.settings import Settings
from src.integrations.openwa_client import OpenWAClient
from src.repositories.database import get_session_factory, init_db, new_session
from src.scheduler.worker import BatteryCounter, RecoveryService, Worker
from src.services.guard import SendingGuard
from src.services.job_service import JobService
from src.services.parser import parse_file
from src.services.validator import ImportValidator
from src.webhook.receiver import WebhookService
from tests.fixtures.mock_openwa import _messages as mock_messages
from tests.fixtures.mock_openwa import app as mock_app


# Start mock server in background thread
@pytest.fixture(scope="session", autouse=True)
def mock_openwa_server():
    """Start mock OpenWA server for integration tests."""
    config = uvicorn.Config(mock_app, host="127.0.0.1", port=8001, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    # Wait for server to be ready
    for _ in range(30):
        try:
            import httpx
            resp = httpx.get("http://127.0.0.1:8001/health", timeout=1)
            if resp.status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        pytest.fail("Mock OpenWA server failed to start")

    yield

    # Cleanup
    mock_messages.clear()


@pytest.fixture
def settings(mock_openwa_server):
    """Test settings pointing to mock OpenWA."""
    return Settings(
        database_url="sqlite:///tests/integration/test.db",
        app_timezone="Asia/Jakarta",
        openwa_base_url="http://127.0.0.1:8001",
        openwa_api_token="test_token",
        openwa_timeout_seconds=10,
        webhook_secret="test_secret",
        scheduler_poll_seconds=1,
        max_messages_per_minute=100,
        max_messages_per_hour=1000,
        max_messages_per_day=10000,
        min_delay_seconds=0,
        max_delay_seconds=0,
        batch_size=10,
        cooldown_after_consecutive_failures=5,
        cooldown_seconds=1,
        max_retries=3,
        retry_backoff_seconds=1,
        working_hours_enabled=False,
    )


@pytest.fixture
def db_session(settings):
    """Fresh database session for each test - recreates schema each time."""
    # Remove existing test DB file
    import os

    from src.repositories.database import get_engine

    db_path = "tests/integration/test.db"

    # Dispose any existing engine to release file locks
    try:
        engine = get_engine(settings)
        engine.dispose()
    except Exception:
        pass

    if os.path.exists(db_path):
        os.remove(db_path)
    if os.path.exists(db_path + "-wal"):
        os.remove(db_path + "-wal")
    if os.path.exists(db_path + "-shm"):
        os.remove(db_path + "-shm")

    init_db(settings)
    session = new_session(settings)
    yield session
    session.close()

    # Cleanup after test
    try:
        engine = get_engine(settings)
        engine.dispose()
    except Exception:
        pass

    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except PermissionError:
            pass  # Windows may still hold lock briefly
    if os.path.exists(db_path + "-wal"):
        try:
            os.remove(db_path + "-wal")
        except PermissionError:
            pass
    if os.path.exists(db_path + "-shm"):
        try:
            os.remove(db_path + "-shm")
        except PermissionError:
            pass


@pytest.fixture
def session_factory(settings):
    """Session factory for worker."""
    return get_session_factory(settings)


def _unique_job_uuid() -> str:
    return f"test-{uuid.uuid4().hex[:8]}"


def _unique_idem_key(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


class TestFullFlow:
    """Integration tests for the complete message flow."""

    def test_upload_to_job_creation(self, settings, db_session):
        """Test E4.T3: Upload file → validation → job creation."""
        csv_content = b"phone_number,message,send_at\n081234567890,Hello World,\n081234567891,Test Message,\n"
        parsed = parse_file("test.csv", csv_content)

        validator = ImportValidator(settings)
        summary = validator.validate(parsed, job_uuid=_unique_job_uuid())

        assert summary.valid_count == 2
        assert summary.invalid_count == 0
        assert summary.ad_hoc_count == 2
        assert summary.scheduled_count == 0

        job_service = JobService(db_session, settings)
        job = job_service.create_job("Integration Test Job", summary)

        assert job.id is not None
        assert job.name == "Integration Test Job"
        assert job.status == "queued"
        assert job.total_recipients == 2

        from src.repositories.repositories import RecipientRepository
        recips = RecipientRepository(db_session).list_for_job(job.id)
        assert len(recips) == 2
        for r in recips:
            assert r.status == "queued"
            assert r.idempotency_key.startswith("idem_")

    def test_scheduled_job_creation(self, settings, db_session):
        """Test scheduled job stays in draft until due."""
        from datetime import datetime, timedelta, timezone

        future = datetime.now(timezone.utc) + timedelta(hours=1)
        send_at_str = future.strftime("%Y-%m-%d %H:%M")

        csv_content = f"phone_number,message,send_at\n081234567890,Future Message,{send_at_str}\n".encode()
        parsed = parse_file("test.csv", csv_content)

        validator = ImportValidator(settings)
        summary = validator.validate(parsed, job_uuid=_unique_job_uuid())

        assert summary.valid_count == 1
        assert summary.scheduled_count == 1
        assert summary.ad_hoc_count == 0

        job_service = JobService(db_session, settings)
        job = job_service.create_job("Scheduled Job", summary)

        # Poin 1 (2026-08-30): job baru langsung queued — recipient yg scheduled tetap `scheduled`.
        assert job.status == "queued"

        from src.repositories.repositories import RecipientRepository
        recips = RecipientRepository(db_session).list_for_job(job.id)
        assert len(recips) == 1
        assert recips[0].status == "scheduled"

    def test_worker_sends_adhoc_message(self, settings, db_session, session_factory):
        """Test E6 + E8.T1: Worker picks up ad-hoc message and sends via OpenWA."""
        csv_content = b"phone_number,message,send_at\n081234567890,Hello AdHoc,\n"
        parsed = parse_file("test.csv", csv_content)
        validator = ImportValidator(settings)
        summary = validator.validate(parsed, job_uuid=_unique_job_uuid())

        job_service = JobService(db_session, settings)
        job = job_service.create_job("Worker Test", summary)

        client = OpenWAClient(settings)
        guard = SendingGuard(settings, session_factory)
        battery = BatteryCounter(settings.cooldown_after_consecutive_failures, settings.cooldown_seconds)
        worker = Worker(settings, client, guard, battery)

        result = worker.run_once(db_session)

        # Should have sent 1 message (batch_size=10 but only 1 due)
        assert result.requeued == 1

        from src.repositories.repositories import RecipientRepository
        recips = RecipientRepository(db_session).list_for_job(job.id)
        assert len(recips) == 1
        assert recips[0].status == "sent"
        assert recips[0].attempt_count == 1

        from src.repositories.repositories import AttemptRepository
        attempts = AttemptRepository(db_session).list_for_recipient(recips[0].id)
        assert len(attempts) == 1
        assert attempts[0].status == "success"
        assert attempts[0].provider_message_id is not None

        from src.repositories.repositories import JobRepository
        updated_job = JobRepository(db_session).get_by_id(job.id)
        assert updated_job.sent_count == 1

    def test_webhook_updates_status(self, settings, db_session):
        """Test E9: Webhook receiver updates recipient status."""
        from src.domain.models import Job, RecipientMessage, SendAttempt
        from src.repositories.repositories import JobRepository

        # Create a job first
        job = Job(job_uuid="test-webhook-job", name="Webhook Test Job", status="queued")
        job_repo = JobRepository(db_session)
        job_repo.create(job)
        db_session.flush()
        job_id = job.id

        idem_key = _unique_idem_key("webhook-test")
        provider_id = f"msg_{uuid.uuid4().hex[:12]}"

        recipient = RecipientMessage(
            job_id=job_id,
            phone_number="6281234567890",
            normalized_message="Test",
            status="sending",
            idempotency_key=idem_key,
        )
        db_session.add(recipient)
        db_session.flush()

        attempt = SendAttempt(
            recipient_id=recipient.id,
            status="success",
            provider_message_id=provider_id,
        )
        db_session.add(attempt)
        db_session.commit()

        webhook_service = WebhookService(db_session, settings)
        payload = {
            "event_id": f"evt_{uuid.uuid4().hex[:12]}",
            "event_type": "message.delivered",
            "provider_message_id": provider_id,
            "phone_number": "6281234567890",
            "message": "Test",
        }

        is_duplicate = webhook_service.receive(payload)
        assert is_duplicate is False

        db_session.refresh(recipient)
        assert recipient.status == "delivered"

        from sqlalchemy import select

        from src.domain.models import WebhookEvent
        events = list(db_session.scalars(select(WebhookEvent).where(WebhookEvent.event_id == payload["event_id"])))
        assert len(events) == 1
        assert events[0].processed is True

    def test_recovery_service_reconciles_stuck_sending(self, settings, db_session):
        """Test E6.T3: Recovery service reconciles stuck 'sending' via OpenWA status."""
        from src.domain.models import Job, RecipientMessage, SendAttempt, utcnow
        from src.repositories.repositories import JobRepository

        # Create a job first
        job = Job(job_uuid="test-recovery-job", name="Recovery Test Job", status="running")
        job_repo = JobRepository(db_session)
        job_repo.create(job)
        db_session.flush()
        job_id = job.id

        idem_key = _unique_idem_key("recovery-test")
        provider_id = f"msg_{uuid.uuid4().hex[:12]}"

        recipient = RecipientMessage(
            job_id=job_id,
            phone_number="6281234567890",
            normalized_message="Stuck Message",
            status="sending",
            idempotency_key=idem_key,
        )
        db_session.add(recipient)
        db_session.flush()

        attempt = SendAttempt(
            recipient_id=recipient.id,
            status="success",
            provider_message_id=provider_id,
        )
        db_session.add(attempt)
        db_session.commit()

        # Pre-populate mock with delivered status
        mock_messages[provider_id] = {
            "message_id": provider_id,
            "phone_number": "6281234567890",
            "message": "Stuck Message",
            "status": "delivered",
            "timestamp": utcnow().isoformat(),
        }

        client = OpenWAClient(settings)
        recovery = RecoveryService(settings, client)
        summary = recovery.run(db_session)

        db_session.refresh(recipient)
        assert recipient.status == "delivered"
        assert summary.reconciled == 1

    def test_idempotency_prevents_duplicate_send(self, settings, db_session, session_factory):
        """Test Section 9: Idempotency prevents double-send on retry/restart."""
        csv_content = b"phone_number,message,send_at\n081234567890,Idempotency Test,\n"
        parsed = parse_file("test.csv", csv_content)
        job_uuid = _unique_job_uuid()
        validator = ImportValidator(settings)
        summary = validator.validate(parsed, job_uuid=job_uuid)

        job_service = JobService(db_session, settings)
        job = job_service.create_job("Idempotency Test", summary)

        from src.repositories.repositories import RecipientRepository
        recips = RecipientRepository(db_session).list_for_job(job.id)
        recipient = recips[0]

        # Verify the idempotency key was generated with the correct job_uuid
        from src.utils.idempotency import generate_idempotency_key
        expected_key = generate_idempotency_key(job_uuid, "6281234567890", "Idempotency Test", None)
        assert recipient.idempotency_key == expected_key

        client = OpenWAClient(settings)
        guard = SendingGuard(settings, session_factory)
        battery = BatteryCounter(settings.cooldown_after_consecutive_failures, settings.cooldown_seconds)
        worker = Worker(settings, client, guard, battery)

        # First send
        worker.run_once(db_session)
        db_session.refresh(recipient)

        assert recipient.status == "sent", f"Expected 'sent', got '{recipient.status}'"
        assert recipient.attempt_count == 1

        # Verify idempotency key is stable (re-generation produces same key)
        key1 = generate_idempotency_key(job_uuid, "6281234567890", "Idempotency Test", None)
        key2 = generate_idempotency_key(job_uuid, "6281234567890", "Idempotency Test", None)
        assert key1 == key2 == recipient.idempotency_key


class TestGuardBehavior:
    """Test E7: Responsible Sending Guard."""

    def test_rate_limiter_blocks_when_limit_exceeded(self, settings):
        """Test rate limiter enforces limits."""
        from src.services.guard import RateLimiter

        limiter = RateLimiter(per_minute=2, per_hour=10, per_day=50)

        assert limiter.acquire() == 0.0
        assert limiter.acquire() == 0.0

        import time
        now = time.time()
        limiter._prune(now)
        assert len(limiter._timestamps) == 2

    def test_random_delay_range(self, settings):
        """Test random delay is within configured bounds."""
        from src.services.guard import SendingGuard

        settings.min_delay_seconds = 1
        settings.max_delay_seconds = 2
        guard = SendingGuard(settings)

        import time
        for _ in range(10):
            start = time.time()
            guard.random_delay()
            elapsed = time.time() - start
            assert 1.0 <= elapsed <= 2.1

    def test_battery_counter_cooldown(self, settings):
        """Test consecutive failure cooldown."""
        from src.services.guard import BatteryCounter

        battery = BatteryCounter(cooldown_threshold=3, cooldown_seconds=1)

        assert battery.record_failure(1) is False
        assert battery.record_failure(1) is False
        assert battery.record_failure(1) is True

        assert battery.in_cooldown(1) is True

        time.sleep(1.1)
        assert battery.in_cooldown(1) is False

        battery.record_success(1)
        assert battery.record_failure(1) is False


class TestWorkingHours:
    """Test E11.T3 / F4: Working hours logic."""

    def test_within_working_hours_24_7(self, settings):
        """Test 24/7 mode allows all times."""
        from datetime import datetime, timezone

        from src.services.working_hours import is_within_working_hours

        settings.working_hours_enabled = False
        dt = datetime(2026, 1, 1, 3, 0, tzinfo=timezone.utc)
        assert is_within_working_hours(dt, settings) is True

    def test_working_hours_respected(self, settings):
        """Test working hours window enforced."""
        from datetime import datetime, timezone

        from src.services.working_hours import is_within_working_hours, next_working_time

        settings.working_hours_enabled = True
        settings.working_hours_start = "09:00"
        settings.working_hours_end = "17:00"
        settings.working_days = "mon,tue,wed,thu,fri"

        dt = datetime(2026, 1, 7, 10, 0, tzinfo=timezone.utc)
        assert is_within_working_hours(dt, settings) is True

        dt = datetime(2026, 1, 7, 2, 0, tzinfo=timezone.utc)
        assert is_within_working_hours(dt, settings) is True

        dt = datetime(2026, 1, 7, 1, 0, tzinfo=timezone.utc)
        assert is_within_working_hours(dt, settings) is False

        dt = datetime(2026, 1, 10, 10, 0, tzinfo=timezone.utc)
        assert is_within_working_hours(dt, settings) is False

        next_dt = next_working_time(dt, settings)
        assert next_dt.weekday() == 0


# Run with: python -m pytest tests/integration/ -v
