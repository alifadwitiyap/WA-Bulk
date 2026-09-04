"""Domain package: ORM models, enums, and state-machine helpers."""
from .enums import (
    ACTIVE_RECIPIENT_STATUSES,
    NON_RETRYABLE_ERRORS,
    RETRYABLE_ERRORS,
    TERMINAL_JOB_STATUSES,
    TERMINAL_RECIPIENT_STATUSES,
    JobStatus,
    RecipientStatus,
)
from .models import (
    AppConfig,
    AuditLog,
    Base,
    Job,
    RecipientMessage,
    SendAttempt,
    WebhookEvent,
    utcnow,
)

__all__ = [
    "Base",
    "Job",
    "RecipientMessage",
    "SendAttempt",
    "WebhookEvent",
    "AppConfig",
    "AuditLog",
    "utcnow",
    "JobStatus",
    "RecipientStatus",
    "TERMINAL_RECIPIENT_STATUSES",
    "TERMINAL_JOB_STATUSES",
    "ACTIVE_RECIPIENT_STATUSES",
    "RETRYABLE_ERRORS",
    "NON_RETRYABLE_ERRORS",
]
