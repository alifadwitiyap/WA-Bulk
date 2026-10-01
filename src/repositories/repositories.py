"""Repository layer — all DB access goes through here (business logic
must not touch the DB directly). Each repository uses a dependency-injected session.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, union_all, update
from sqlalchemy.orm import Session

from src.domain.models import (
    AppConfig,
    AuditLog,
    Job,
    RecipientMessage,
    SendAttempt,
    WebhookEvent,
    utcnow,
)


class JobRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, job: Job) -> Job:
        self.session.add(job)
        self.session.flush()
        return job

    def get_by_id(self, job_id: int) -> Job | None:
        return self.session.get(Job, job_id)

    def get_by_uuid(self, job_uuid: str) -> Job | None:
        return self.session.scalar(select(Job).where(Job.job_uuid == job_uuid))

    def list_jobs(self, status: str | None = None, limit: int = 100, offset: int = 0) -> list[Job]:
        stmt = select(Job).order_by(Job.created_at.desc()).limit(limit).offset(offset)
        if status:
            stmt = stmt.where(Job.status == status)
        return list(self.session.scalars(stmt))

    def update_status(self, job: Job, new_status: str) -> Job:
        job.status = new_status
        job.updated_at = utcnow()
        self.session.flush()
        return job

    def counts_by_status(self) -> dict[str, int]:
        rows = self.session.execute(
            select(Job.status, func.count()).group_by(Job.status)
        ).all()
        return {status: count for status, count in rows}


class RecipientRepository:
    def __init__(self, session: Session):
        self.session = session

    def bulk_create(self, recipients: list[RecipientMessage]) -> None:
        self.session.add_all(recipients)
        self.session.flush()

    def get_by_id(self, recipient_id: int) -> RecipientMessage | None:
        return self.session.get(RecipientMessage, recipient_id)

    def get_by_idempotency_key(self, key: str) -> RecipientMessage | None:
        return self.session.scalar(
            select(RecipientMessage).where(RecipientMessage.idempotency_key == key)
        )

    def list_for_job(
        self,
        job_id: int,
        status: list[str] | None = None,
        phone: str | None = None,
        limit: int = 500,
        offset: int = 0,
    ) -> list[RecipientMessage]:
        stmt = select(RecipientMessage).where(RecipientMessage.job_id == job_id)
        if status:
            stmt = stmt.where(RecipientMessage.status.in_(status))
        if phone:
            stmt = stmt.where(RecipientMessage.phone_number.like(f"%{phone}%"))
        stmt = stmt.order_by(RecipientMessage.id).limit(limit).offset(offset)
        return list(self.session.scalars(stmt))

    def counts_for_job(self, job_id: int) -> dict[str, int]:
        rows = self.session.execute(
            select(RecipientMessage.status, func.count())
            .where(RecipientMessage.job_id == job_id)
            .group_by(RecipientMessage.status)
        ).all()
        return {status: count for status, count in rows}

    def counts_all(self) -> dict[str, int]:
        rows = self.session.execute(
            select(RecipientMessage.status, func.count()).group_by(RecipientMessage.status)
        ).all()
        return {status: count for status, count in rows}

    def due_recipients(self, now: datetime, batch_size: int) -> list[RecipientMessage]:
        """Recipients eligible to send: queued (or scheduled now past send_at) within active jobs.

        Defense-in-depth: a job in a non-active state (paused/cancelled/blocked)
        must never produce due recipients, even if its recipients are still
        marked `queued` from before the pause. See WA-Bulk Guard Bypass 2026-09-03.

        Performance: the naive `status IN ('queued','scheduled')` form spans two
        index ranges, so SQLite cannot satisfy `ORDER BY send_at, id` from
        ix_recipient_status_send_at and falls back to a TEMP B-TREE sort over
        *every* eligible row. That cost grows with queue depth (the normal state
        right after a large upload) and was the measured hot path in the worker
        poll loop. We instead run one index-ordered branch per status, cap each
        at batch_size, and merge — equivalent to the global top-N because a
        recipient holds exactly one status, but without the full-queue sort.
        """
        from src.domain.enums import JobStatus

        active_job_statuses = [
            JobStatus.QUEUED.value,
            JobStatus.RUNNING.value,
            JobStatus.DRAFT.value,
        ]
        due_statuses = ["queued", "scheduled"]

        branches = [
            select(RecipientMessage.id.label("id"), RecipientMessage.send_at.label("send_at"))
            .join(Job, RecipientMessage.job_id == Job.id)
            .where(
                RecipientMessage.status == status,
                Job.status.in_(active_job_statuses),
                (RecipientMessage.send_at <= now) | (RecipientMessage.send_at.is_(None)),
            )
            .order_by(RecipientMessage.send_at.asc().nullsfirst(), RecipientMessage.id.asc())
            .limit(batch_size)
            .subquery()
            for status in due_statuses
        ]
        merged = union_all(*[select(b.c.id, b.c.send_at) for b in branches]).subquery()
        stmt = (
            select(RecipientMessage)
            .join(merged, RecipientMessage.id == merged.c.id)
            .order_by(merged.c.send_at.asc().nullsfirst(), merged.c.id.asc())
            .limit(batch_size)
        )
        return list(self.session.scalars(stmt))

    def stale_active_recipients(self) -> list[RecipientMessage]:
        """Recipients stuck in sending/unknown (crash mid-send) needing reconciliation."""
        return list(
            self.session.scalars(
                select(RecipientMessage).where(
                    RecipientMessage.status.in_(["sending", "unknown"])
                )
            )
        )

    def update_status(self, recipient: RecipientMessage, new_status: str) -> RecipientMessage:
        recipient.status = new_status
        recipient.updated_at = utcnow()
        self.session.flush()
        return recipient

    def reserve_attempt(self, recipient: RecipientMessage) -> bool:
        """Atomically move recipient from queued -> sending, i.e. claim it for sending.

        Uses a conditional UPDATE so concurrent workers cannot both claim the same row.
        Returns True if this caller won the claim.
        """
        result = self.session.execute(
            update(RecipientMessage)
            .where(
                RecipientMessage.id == recipient.id,
                RecipientMessage.status.in_(["queued", "scheduled"]),
            )
            .values(status="sending", updated_at=utcnow())
        )
        self.session.flush()
        if result.rowcount == 1:
            recipient.status = "sending"
            return True
        return False


class AttemptRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, attempt: SendAttempt) -> SendAttempt:
        self.session.add(attempt)
        self.session.flush()
        return attempt

    def list_for_recipient(self, recipient_id: int) -> list[SendAttempt]:
        return list(
            self.session.scalars(
                select(SendAttempt)
                .where(SendAttempt.recipient_id == recipient_id)
                .order_by(SendAttempt.created_at.desc())
            )
        )


class WebhookRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, event: WebhookEvent) -> WebhookEvent:
        self.session.add(event)
        self.session.flush()
        return event

    def exists(self, event_id: str) -> bool:
        return self.session.scalar(
            select(func.count()).select_from(WebhookEvent).where(WebhookEvent.event_id == event_id)
        ) > 0


class ConfigRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, key: str) -> AppConfig | None:
        return self.session.scalar(select(AppConfig).where(AppConfig.config_key == key))

    def set(self, key: str, value: str, is_secret: bool = False) -> AppConfig:
        row = self.get(key)
        if row is None:
            row = AppConfig(config_key=key, config_value=value, is_secret=is_secret)
            self.session.add(row)
        else:
            row.config_value = value
            row.is_secret = is_secret
            row.updated_at = utcnow()
        self.session.flush()
        return row

    def all(self) -> list[AppConfig]:
        return list(self.session.scalars(select(AppConfig).order_by(AppConfig.config_key)))


class AuditRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, audit: AuditLog) -> AuditLog:
        self.session.add(audit)
        self.session.flush()
        return audit

    def list(self, limit: int = 100, offset: int = 0, action: str | None = None) -> list[AuditLog]:
        stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        return list(self.session.scalars(stmt))
