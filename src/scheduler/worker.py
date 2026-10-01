"""Worker & scheduler — polls due recipients, sends via OpenWA with guard,
records attempts, and handles restart recovery.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.domain.enums import (
    JobStatus,
    RecipientStatus,
)
from src.domain.models import (
    Job,
    RecipientMessage,
    SendAttempt,
    utcnow,
)
from src.integrations.openwa_client import OpenWAClient, SendResult
from src.repositories.repositories import (
    AttemptRepository,
    ConfigRepository,
    JobRepository,
    RecipientRepository,
)
from src.services.guard import BatteryCounter, SendingGuard
from src.services.working_hours import is_within_working_hours, next_working_time

logger = logging.getLogger(__name__)


def _attach_wh_reloader(settings: Settings, session_factory) -> Settings:
    """Attach a ``_reload_wh_from_db`` method to ``settings`` so the working
    hours helpers can pick up the latest AppConfig rows on every guard check.

    ``eff_settings`` is a frozen snapshot of AppConfig captured at worker
    boot via ``load_effective_settings``. If the user edits the window via the
    Settings page after the worker boots, the snapshot stays stale and
    ``is_within_working_hours`` keeps evaluating against the old window. By
    exposing a per-call DB read through this attribute, the worker always
    evaluates against fresh data without rebuilding the Settings object.
    """
    def _reload_wh() -> tuple[str, str, list[str]]:
        if session_factory is None:
            return (
                settings.working_hours_start,
                settings.working_hours_end,
                list(settings.working_days_list),
            )
        session = session_factory()
        try:
            cfg = ConfigRepository(session)
            start_row = cfg.get("working_hours_start")
            end_row = cfg.get("working_hours_end")
            days_row = cfg.get("working_days")
            start = start_row.config_value.strip() if start_row and start_row.config_value else settings.working_hours_start
            end = end_row.config_value.strip() if end_row and end_row.config_value else settings.working_hours_end
            if days_row and days_row.config_value:
                days = [d.strip().lower() for d in days_row.config_value.split(",") if d.strip()]
            else:
                days = list(settings.working_days_list)
            return start, end, days
        finally:
            session.close()

    try:
        settings._reload_wh_from_db = _reload_wh
    except Exception:
        # Frozen models / slots — fall back to snapshot values.
        logger.debug("could not attach _reload_wh_from_db to settings; using snapshot")
    return settings


@dataclass
class RecoverySummary:
    requeued: int = 0
    reconciled: int = 0
    skipped: int = 0
    blocked: int = 0


class Worker:
    """Sends due messages one at a time, honoring the responsible-sending guard."""

    def __init__(
        self,
        settings: Settings,
        client: OpenWAClient,
        guard: SendingGuard,
        battery: BatteryCounter,
        session_factory=None,
    ):
        self.settings = _attach_wh_reloader(settings, session_factory)
        self.client = client
        self.guard = guard
        self.battery = battery
        self._stop = threading.Event()
        self._kill_switch = False
        # Thread-safe lock for shared state access
        self._lock = threading.Lock()

    def set_kill_switch(self, enabled: bool) -> None:
        self._kill_switch = enabled

    def stop(self) -> None:
        self._stop.set()

    def _is_blocked_by_guard(self) -> bool:
        """Return True if a guard rule currently blocks sending.

        Combines: global kill-switch (from DB) and working-hours window
        (from DB if available, fallback to Settings). Single source of truth
        so all guard decisions are consistent.
        """
        kill_db = self.guard.kill_switch_enabled
        if self._kill_switch or kill_db:
            logger.info(
                "guard: BLOCKED (kill_switch self=%s db=%s)",
                self._kill_switch, kill_db,
            )
            return True
        # Working hours — hot-reload from DB (AppConfig) so Settings page edits
        # take effect without restart. Pass `enabled=wh_enabled` to the time-window
        # check so the DB flag (not the env-backed Settings) is the source of truth.
        wh_enabled = self.guard.working_hours_enabled
        if wh_enabled:
            within = is_within_working_hours(
                utcnow(), self.settings, enabled=wh_enabled
            )
            if not within:
                logger.info(
                    "guard: BLOCKED (working_hours outside window; wh_enabled=%s)",
                    wh_enabled,
                )
                return True
        # Allowed — log at DEBUG so a passing check is also traceable in ops logs.
        logger.debug(
            "guard: OK (kill_switch=%s, wh_enabled=%s)",
            self._kill_switch or kill_db, wh_enabled,
        )
        return False

    def _process_one(self, session: Session, recipient: RecipientMessage) -> None:
        recips = RecipientRepository(session)
        attempts = AttemptRepository(session)
        jobs = JobRepository(session)

        # Guard: kill switch + working hours MUST be evaluated BEFORE the atomic
        # `reserve_attempt` (queued/scheduled -> sending). Otherwise, if the
        # check fails after reservation, the row stays `sending` and the
        # next poll cycle will pick it up again — bypassing the guard.
        # See WA-Bulk Guard Bypass incident 2026-09-03 (findings.md).
        if self._is_blocked_by_guard():
            logger.info(
                "guard: skip recipient id=%s (kill_switch or outside working hours)",
                recipient.id,
            )
            return

        # Guard: per-job failure cooldown. After N consecutive failures the
        # job's battery trips and no further attempts are made until the
        # cooldown expires (previously BatteryCounter.in_cooldown was never
        # consulted, so this advertised safety control was inert).
        if self.battery.in_cooldown(recipient.job_id):
            logger.info(
                "guard: skip recipient id=%s (job=%s in cooldown)",
                recipient.id, recipient.job_id,
            )
            return

        # Reserve (queued/scheduled -> sending) atomically.
        if not recips.reserve_attempt(recipient):
            return  # another worker claimed it

        # Guard: rate limit slot.
        self.guard.wait_for_slot()

        result = self.client.send_text(
            recipient.phone_number, recipient.normalized_message, recipient.idempotency_key
        )

        attempt = SendAttempt(
            recipient_id=recipient.id,
            status=_attempt_status(result),
            error_category=result.error_category,
            error_message=result.error_message,
            provider_message_id=result.provider_message_id,
            raw_response=result.raw_response,
        )
        attempts.create(attempt)
        recipient.attempt_count += 1

        job = jobs.get_by_id(recipient.job_id)

        if result.success:
            recips.update_status(recipient, RecipientStatus.SENT.value)
            self.battery.record_success(recipient.job_id)
            self._bump_job_counts(session, recipient.job_id, sent=True)
        else:
            # Persist the failure detail so Job Detail's Error columns are not
            # blank (the UI reads last_error_category / last_error_message).
            recipient.last_error_category = result.error_category
            recipient.last_error_message = result.error_message
            self._handle_failure(session, recipient, result, job, jobs, recips)

    def _handle_failure(
        self,
        session: Session,
        recipient: RecipientMessage,
        result: SendResult,
        job: Job | None,
        jobs: JobRepository,
        recips: RecipientRepository,
    ) -> None:
        from src.domain.enums import RETRYABLE_ERRORS

        cat = result.error_category or "unknown"
        retryable = cat in RETRYABLE_ERRORS
        max_retries = self.settings.max_retries

        # Auto-retry OpenWA session if it got stuck (disconnected / needs scan).
        if cat in ("auth", "validation", "network"):
            try:
                ok, msg = self.client.ensure_session_started()
                if not ok:
                    logger.warning("OpenWA session auto-start: %s", msg)
            except Exception as exc:  # pragma: no cover - defensive
                logger.debug("ensure_session_started failed: %s", exc)

        if retryable and recipient.attempt_count < max_retries:
            # schedule retry with exponential backoff: push send_at into the future
            backoff_seconds = self.settings.retry_backoff_seconds * (
                2 ** (recipient.attempt_count - 1)
            )
            from datetime import timedelta

            recipient.send_at = utcnow() + timedelta(seconds=backoff_seconds)
            recips.update_status(recipient, RecipientStatus.QUEUED.value)
        else:
            recips.update_status(recipient, RecipientStatus.FAILED.value)
            self._bump_job_counts(session, recipient.job_id, failed=True)

        if job is not None:
            self.battery.record_failure(job.id)
        # Cooldown is enforced at the start of _process_one via
        # battery.in_cooldown(); no job-level block is set here.

    def _bump_job_counts(self, session: Session, job_id: int, sent: bool = False, failed: bool = False) -> None:
        jobs = JobRepository(session)
        job = jobs.get_by_id(job_id)
        if job is None:
            return
        # WA-Bulk Issue #3: enforce sent_count + failed_count <= total_recipients.
        # Without this guard, a job can drift to "sent > total" when the worker
        # double-claims recipients (concurrent poll cycles) or when duplicate
        # rows were inserted with a mismatched total_recipients. We log + skip
        # rather than raise so one bad row doesn't kill the whole batch — but
        # the invariant is preserved from the UI's perspective.
        if sent:
            if job.sent_count >= job.total_recipients and job.total_recipients > 0:
                logger.warning(
                    "invariant: refusing to bump sent_count for job=%s (already at total=%s)",
                    job_id, job.total_recipients,
                )
            else:
                job.sent_count += 1
        if failed:
            if job.failed_count + job.sent_count >= job.total_recipients and job.total_recipients > 0:
                logger.warning(
                    "invariant: refusing to bump failed_count for job=%s (sent+failed would exceed total=%s)",
                    job_id, job.total_recipients,
                )
            else:
                job.failed_count += 1
        self._maybe_complete_job(session, job)

    def _maybe_complete_job(self, session: Session, job: Job) -> None:
        counts = RecipientRepository(session).counts_for_job(job.id)
        active = sum(
            count
            for status, count in counts.items()
            if status not in {s.value for s in (
                RecipientStatus.SENT, RecipientStatus.DELIVERED, RecipientStatus.READ,
                RecipientStatus.FAILED, RecipientStatus.INVALID, RecipientStatus.CANCELLED,
            )}
        )
        if active == 0:
            if job.failed_count > 0 or job.invalid_count > 0:
                JobRepository(session).update_status(job, JobStatus.COMPLETED_WITH_ERRORS.value)
            else:
                JobRepository(session).update_status(job, JobStatus.COMPLETED.value)

    def run_once(self, session: Session) -> RecoverySummary:
        """One poll cycle: send up to batch_size due recipients."""
        recips = RecipientRepository(session)
        # Keep the cooldown thresholds in step with hot-reloaded Settings.
        self.battery.threshold = max(1, int(self.settings.cooldown_after_consecutive_failures))
        self.battery.cooldown_seconds = int(self.settings.cooldown_seconds)
        batch = self.guard.batch_size()

        due = recips.due_recipients(utcnow(), batch)
        sent_count = 0
        for recipient in due:
            if self._stop.is_set() or self._kill_switch:
                break
            # Per-recipient check is in _process_one (defense in depth).
            # Outer short-circuit on WH saves fetching when guard is active.
            wh_enabled = self.guard.working_hours_enabled
            if wh_enabled and not is_within_working_hours(
                utcnow(), self.settings, enabled=wh_enabled
            ):
                logger.info(
                    "guard: run_once break (working_hours outside window; wh_enabled=%s, due=%d)",
                    wh_enabled, len(due),
                )
                break
            self._process_one(session, recipient)
            sent_count += 1
            self.guard.random_delay()

        session.commit()
        return RecoverySummary(requeued=sent_count)


def _attempt_status(result: SendResult) -> str:
    if result.success:
        return "success"
    if result.error_category in ("network", "timeout"):
        return "timeout"
    return "error"


class Scheduler:
    """Background loop that periodically runs the worker's poll cycle."""

    def __init__(self, settings: Settings, session_factory, worker: Worker):
        self.settings = settings
        self.session_factory = session_factory
        self.worker = worker
        self._stop = threading.Event()
        self.last_poll_at: float | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.worker.stop()

    def _loop(self) -> None:
        while not self._stop.is_set():
            session = self.session_factory()
            try:
                # Periodic session auto-recovery: if OpenWA server is up but the
                # session is disconnected/scannedQR, try POST /start in the loop.
                try:
                    ok, msg = self.worker.client.ensure_session_started()
                    if not ok:
                        logger.warning("auto session check: %s", msg)
                    elif "ready" in msg or "started" in msg:
                        logger.info("auto session check: %s", msg)
                except Exception as exc:  # pragma: no cover - defensive
                    logger.debug("periodic session auto-start failed: %s", exc)

                self.worker.run_once(session)
                self.last_poll_at = time.time()
            except Exception:  # noqa: BLE001 - keep worker alive
                logger.exception("worker cycle failed; continuing")
            finally:
                session.close()
            self._stop.wait(self.settings.scheduler_poll_seconds)


class RecoveryService:
    """Restart recovery: requeue due items, reconcile stuck 'sending'."""

    def __init__(self, settings: Settings, client: OpenWAClient, session_factory=None):
        self.settings = _attach_wh_reloader(settings, session_factory)
        self.client = client

    def run(self, session: Session) -> RecoverySummary:
        summary = RecoverySummary()
        recips = RecipientRepository(session)
        attempts = AttemptRepository(session)
        now = utcnow()

        # Reconcile stuck sending/unknown first (check provider status).
        for r in recips.stale_active_recipients():
            provider_id = self._latest_provider_id(attempts, r.id)
            if provider_id:
                status_data = self.client.get_message_status(provider_id)
                if status_data and status_data.get("status") in ("sent", "delivered", "read"):
                    recips.update_status(r, status_data["status"])
                    summary.reconciled += 1
                    continue
            # unknown -> requeue to retry safely
            recips.update_status(r, RecipientStatus.QUEUED.value)
            summary.reconciled += 1

        # Requeue overdue scheduled/queued (respect policy + working hours).
        # Use hot-reloaded WH flag from AppConfig DB; fallback to env Settings.
        from src.services.guard import SendingGuard

        wh_enabled = SendingGuard(self.settings, None).working_hours_enabled
        for r in recips.due_recipients(now, 1000):
            if (
                r.send_at is not None
                and wh_enabled
                and not is_within_working_hours(now, self.settings, enabled=wh_enabled)
            ):
                r.send_at = next_working_time(now, self.settings, enabled=wh_enabled)
                recips.update_status(r, RecipientStatus.SCHEDULED.value)
                summary.skipped += 1
                continue
            recips.update_status(r, RecipientStatus.QUEUED.value)
            summary.requeued += 1

        # Jangan block job saat OpenWA down — biarkan tetap queued agar bisa retry.
        # Sebelumnya: set BLOCKED, sekarang: biarkan, worker akan retry dengan backoff
        # dan setelah max_retries akan jadi FAILED → COMPLETED_WITH_ERRORS (bukan blocked).
        if not self.client.health_check():
            summary.blocked += 1

        session.commit()
        return summary

    @staticmethod
    def _latest_provider_id(attempts: AttemptRepository, recipient_id: int) -> str | None:
        for a in attempts.list_for_recipient(recipient_id):
            if a.provider_message_id:
                return a.provider_message_id
        return None
