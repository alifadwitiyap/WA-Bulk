"""Status enums and state machines per Project.md Section 9."""
from __future__ import annotations

import enum


class JobStatus(str, enum.Enum):
    """Job-level lifecycle states."""

    DRAFT = "draft"
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"


class RecipientStatus(str, enum.Enum):
    """Recipient/message-level lifecycle states."""

    PENDING = "pending"
    SCHEDULED = "scheduled"
    QUEUED = "queued"
    SENDING = "sending"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    INVALID = "invalid"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"  # result uncertain (timeout), pending reconciliation


# Terminal recipient statuses: never re-sent automatically (Section 9 / 11).
TERMINAL_RECIPIENT_STATUSES: frozenset[RecipientStatus] = frozenset(
    {
        RecipientStatus.SENT,
        RecipientStatus.DELIVERED,
        RecipientStatus.READ,
        RecipientStatus.FAILED,
        RecipientStatus.INVALID,
        RecipientStatus.CANCELLED,
    }
)

# Terminal job statuses.
TERMINAL_JOB_STATUSES: frozenset[JobStatus] = frozenset(
    {
        JobStatus.COMPLETED,
        JobStatus.COMPLETED_WITH_ERRORS,
        JobStatus.CANCELLED,
    }
)

# Statuses that mean a recipient is waiting to be (or currently) processed.
ACTIVE_RECIPIENT_STATUSES: frozenset[RecipientStatus] = frozenset(
    {
        RecipientStatus.PENDING,
        RecipientStatus.SCHEDULED,
        RecipientStatus.QUEUED,
        RecipientStatus.SENDING,
        RecipientStatus.UNKNOWN,
        RecipientStatus.PAUSED,
    }
)

# Retryable error categories (string labels recorded on attempts).
RETRYABLE_ERRORS: frozenset[str] = frozenset(
    {"network", "rate_limit", "timeout", "server_error"}
)
NON_RETRYABLE_ERRORS: frozenset[str] = frozenset(
    {"auth", "validation", "not_found", "recipient_invalid"}
)
