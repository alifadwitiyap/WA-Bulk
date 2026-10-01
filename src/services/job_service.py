"""Job creation & lifecycle service.

Business logic for creating jobs from validated rows, and for pause/resume/cancel
transitions. Uses repositories — never touches the DB directly.
"""
from __future__ import annotations

import uuid
from datetime import timezone

from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.domain.enums import JobStatus, RecipientStatus
from src.domain.models import AuditLog, Job, RecipientMessage, utcnow
from src.repositories.repositories import (
    AuditRepository,
    JobRepository,
    RecipientRepository,
)
from src.services.validator import ValidationSummary


class JobService:
    def __init__(self, session: Session, settings: Settings):
        self.session = session
        self.settings = settings
        self.jobs = JobRepository(session)
        self.recipients = RecipientRepository(session)
        self.audit = AuditRepository(session)

    def create_job(
        self,
        name: str,
        summary: ValidationSummary,
        job_uuid: str | None = None,
    ) -> Job:
        """Create a Job and its recipient records from a validation summary.

        Job status: langsung 'queued' (user request poin 1) — baik ad hoc maupun scheduled.
        Recipients: 'scheduled' atau 'queued' accordingly.
        """
        if job_uuid is None:
            job_uuid = str(uuid.uuid4())
        job = Job(job_uuid=job_uuid, name=name, status=JobStatus.QUEUED.value)
        job.total_recipients = summary.valid_count
        self.jobs.create(job)

        recipients: list[RecipientMessage] = []
        for row in summary.normalized_rows:
            status = (
                RecipientStatus.SCHEDULED.value
                if row.send_at is not None
                else RecipientStatus.QUEUED.value
            )
            # Use the idempotency_key already generated during validation
            recipients.append(
                RecipientMessage(
                    job_id=job.id,
                    phone_number=row.phone_number,
                    normalized_message=row.message,
                    send_at=row.send_at,
                    name=row.name,
                    external_id=row.external_id,
                    status=status,
                    idempotency_key=row.idempotency_key,
                )
            )

        if recipients:
            self.recipients.bulk_create(recipients)

        # Poin 1: job baru langsung queued — tidak ada draft lagi
        job.invalid_count = summary.invalid_count

        self.audit.create(
            AuditLog(
                action="create_job",
                entity_type="job",
                entity_id=str(job.id),
                user="owner",
                changes=f"created job with {summary.valid_count} valid, {summary.invalid_count} invalid",
            )
        )
        self.session.commit()
        return job

    def pause_job(self, job: Job) -> Job:
        # WA-Bulk Issue #8: idempotent pause. If the job is already paused
        # (or in a terminal state where pause is a no-op), skip the audit
        # write so the log doesn't fill with duplicate `pause_job` rows
        # 2 seconds apart. Return the job unchanged.
        if job.status == JobStatus.PAUSED.value:
            return job
        if job.status in (JobStatus.COMPLETED.value, JobStatus.COMPLETED_WITH_ERRORS.value, JobStatus.CANCELLED.value):
            return job
        for r in self.recipients.list_for_job(job.id):
            if r.status in (RecipientStatus.QUEUED.value, RecipientStatus.SCHEDULED.value):
                self.recipients.update_status(r, RecipientStatus.PAUSED.value)
        self.jobs.update_status(job, JobStatus.PAUSED.value)
        self._audit("pause_job", job)
        self.session.commit()
        return job

    def resume_job(self, job: Job) -> Job:
        # Poin 3: completed / cancelled tidak bisa di-resume lagi.
        # Kalau canceled karena mati, status harusnya error/completed_with_errors bukan cancelled — jadi error masih bisa resume, cancelled tidak.
        if job.status in (JobStatus.COMPLETED.value, JobStatus.COMPLETED_WITH_ERRORS.value, JobStatus.CANCELLED.value):
            raise ValueError(f"Job {job.status} tidak bisa di-resume lagi.")
        # WA-Bulk Issue #8: idempotent resume. If the job is already queued
        # and all recipients are already in active state, no-op to avoid
        # duplicate audit rows from rapid click-spam.
        if job.status == JobStatus.QUEUED.value:
            recips = self.recipients.list_for_job(job.id)
            if recips and all(r.status in (RecipientStatus.QUEUED.value, RecipientStatus.SENT.value, RecipientStatus.DELIVERED.value, RecipientStatus.READ.value) for r in recips):
                return job
        now = utcnow()
        # Respect Working Hours on resume: recipients outside the WH window
        # stay in `scheduled` (deferred) instead of going back to `queued`.
        # Otherwise the worker would pick them up immediately, bypass the
        # guard, and mark the job complete (WA-Bulk Guard Bypass 2026-09-03).
        # Read WH enabled flag from AppConfig (DB) directly so the resume path
        # doesn't depend on SendingGuard's session_factory plumbing.
        from src.repositories.repositories import ConfigRepository
        from src.services.working_hours import (
            is_within_working_hours,
            next_working_time,
        )

        wh_row = ConfigRepository(self.session).get("working_hours_enabled")
        wh_enabled = bool(self.settings.working_hours_enabled)
        if wh_row is not None and wh_row.config_value is not None:
            wh_enabled = wh_row.config_value.strip().lower() in ("true", "1", "yes", "on")
        within = (
            is_within_working_hours(now, self.settings, enabled=wh_enabled)
            if wh_enabled
            else True
        )
        for r in self.recipients.list_for_job(job.id):
            if r.status == RecipientStatus.PAUSED.value:
                # Normalize send_at to UTC tz-aware. The DB column may store
                # naive datetimes (legacy rows, older SQLAlchemy versions), and
                # ``now`` from utcnow() is always tz-aware — comparing them
                # raises TypeError, which silently rolls back the whole resume
                # transaction and leaves the job stuck in 'paused'.
                # Treat naive values as UTC (matches the column semantics).
                send_at = r.send_at
                if send_at is not None and send_at.tzinfo is None:
                    send_at = send_at.replace(tzinfo=timezone.utc)
                if not within and (send_at is None or send_at <= now):
                    # Outside WH + no future send_at → defer to next window.
                    r.send_at = next_working_time(now, self.settings, enabled=wh_enabled)
                    self.recipients.update_status(r, RecipientStatus.SCHEDULED.value)
                else:
                    new_status = (
                        RecipientStatus.QUEUED.value
                        if send_at is None or send_at <= now
                        else RecipientStatus.SCHEDULED.value
                    )
                    self.recipients.update_status(r, new_status)
        self.jobs.update_status(job, JobStatus.QUEUED.value)
        self._audit("resume_job", job)
        self.session.commit()
        return job

    def cancel_job(self, job: Job) -> Job:
        for r in self.recipients.list_for_job(job.id):
            if r.status not in ("sent", "delivered", "read", "failed", "invalid", "cancelled"):
                self.recipients.update_status(r, RecipientStatus.CANCELLED.value)
        self.jobs.update_status(job, JobStatus.CANCELLED.value)
        self._audit("cancel_job", job)
        self.session.commit()
        return job

    def retry_recipient(self, recipient: RecipientMessage) -> RecipientMessage:
        """Explicit user-initiated retry of a failed recipient.

        If the parent job is already in a terminal state (completed /
        completed_with_errors / cancelled) it would never be polled again, so
        the requeued recipient would sit in `queued` forever. Reopen the job
        and release the failed slot so the worker can actually pick it up.
        """
        job = self.jobs.get_by_id(recipient.job_id)
        was_failed = recipient.status == RecipientStatus.FAILED.value
        recipient.status = RecipientStatus.QUEUED.value
        recipient.attempt_count = 0
        recipient.last_error_category = None
        recipient.last_error_message = None
        recipient.updated_at = utcnow()
        if job is not None:
            if was_failed and job.failed_count > 0:
                job.failed_count -= 1
            if job.status in (
                JobStatus.COMPLETED.value,
                JobStatus.COMPLETED_WITH_ERRORS.value,
                JobStatus.CANCELLED.value,
            ):
                self.jobs.update_status(job, JobStatus.QUEUED.value)
        self.session.commit()
        self._audit("retry_recipient", job or recipient.job, f"recipient_id={recipient.id}")
        return recipient

    def _audit(self, action: str, job: Job, note: str = "") -> None:
        self.audit.create(
            AuditLog(
                action=action,
                entity_type="job",
                entity_id=str(job.id),
                user="owner",
                changes=note or f"job -> {job.status}",
            )
        )
