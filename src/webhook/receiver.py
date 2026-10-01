"""Webhook receiver & event reconciliation.

Persists raw events (redacted), maps them to recipients via provider_message_id,
applies idempotent status updates, and reconciles stuck 'sending' records.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging

from sqlalchemy.orm import Session

from src.config.settings import Settings
from src.domain.enums import TERMINAL_RECIPIENT_STATUSES, RecipientStatus
from src.domain.models import WebhookEvent
from src.repositories.repositories import (
    AttemptRepository,
    AuditRepository,
    RecipientRepository,
    WebhookRepository,
)

logger = logging.getLogger(__name__)

# Map OpenWA event types to recipient statuses (REAL SPEC v0.23 + legacy).
# OpenWA webhook events: message.received, message.sent, message.ack, message.failed, etc.
# For ack, the payload's ack value determines delivered/read. Legacy message.delivered/read kept for mock/tests.
_EVENT_STATUS_MAP = {
    "message.sent": RecipientStatus.SENT.value,
    "message.ack": RecipientStatus.DELIVERED.value,  # ack 1=sent 2=delivered 3=read — handled separately
    "message.delivered": RecipientStatus.DELIVERED.value,  # legacy / mock
    "message.read": RecipientStatus.READ.value,  # legacy / mock
    "message.failed": RecipientStatus.FAILED.value,
    "message.received": RecipientStatus.SENT.value,
    "sent": RecipientStatus.SENT.value,
    "delivered": RecipientStatus.DELIVERED.value,
    "read": RecipientStatus.READ.value,
    "failed": RecipientStatus.FAILED.value,
    "error": RecipientStatus.FAILED.value,
}

# Fields to strip from raw payload before persisting (privacy, Section 13).
_SENSITIVE_KEYS = {"message", "text", "body", "content"}

# Allowed forward transitions for webhook even though SENT/DELIVERED are "terminal".
# sent -> delivered -> read is a natural progression.
_WEBHOOK_FORWARD = {
    RecipientStatus.SENT.value: {RecipientStatus.DELIVERED.value, RecipientStatus.READ.value, RecipientStatus.FAILED.value},
    RecipientStatus.DELIVERED.value: {RecipientStatus.READ.value, RecipientStatus.FAILED.value},
}


def _is_webhook_transition_allowed(current: str, new: str) -> bool:
    """Webhook may update terminal SENT/DELIVERED forward, but not overwrite other terminals."""
    if current == new:
        return False
    if current not in {s.value for s in TERMINAL_RECIPIENT_STATUSES}:
        return True
    # Terminal but allow forward progression sent->delivered->read
    allowed = _WEBHOOK_FORWARD.get(current)
    return allowed is not None and new in allowed


def validate_signature(body: bytes, signature: str, secret: str) -> bool:
    """Validate HMAC-SHA256 signature (if OPENWA provides one)."""
    if not secret or secret == "change_me":
        return True  # no secret configured -> skip validation
    if not signature:
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def redact_payload(payload: dict) -> str:
    """Return JSON without sensitive message content (recursively).

    Sensitive keys must be stripped at every depth: real OpenWA wraps the
    message body inside a nested ``payload``/``data`` object, so a top-level
    filter would persist the raw message text into the audit trail.
    """
    def _clean(obj):
        if isinstance(obj, dict):
            return {
                k: ("[REDACTED]" if k in _SENSITIVE_KEYS else _clean(v))
                for k, v in obj.items()
            }
        if isinstance(obj, list):
            return [_clean(v) for v in obj]
        return obj

    return json.dumps(_clean(payload))


class WebhookService:
    def __init__(self, session: Session, settings: Settings):
        self.session = session
        self.settings = settings
        self.events = WebhookRepository(session)
        self.recipients = RecipientRepository(session)
        self.attempts = AttemptRepository(session)
        self.audit = AuditRepository(session)

    def receive(self, payload: dict, headers: dict | None = None) -> bool:
        """Process an incoming webhook event.

        Returns True if the event was already seen (duplicate) — still safe/idempotent.
        """
        headers = headers or {}
        event_id = payload.get("event_id") or payload.get("id") or payload.get("messageId")
        # OpenWA v0.23 sends {event: "message.ack", payload: {...}} or flat {event, data}
        event_type = (
            payload.get("event")
            or payload.get("event_type")
            or payload.get("type")
            or payload.get("eventType")
        )
        # payload may be nested inside "payload" or "data"
        inner = payload.get("payload") if isinstance(payload.get("payload"), dict) else None
        if inner and not event_type:
            event_type = inner.get("event") or inner.get("type")
        # provider_message_id may be in payload.id, payload.payload.id, payload.messageId, etc.
        provider_message_id = (
            payload.get("provider_message_id")
            or payload.get("messageId")
            or payload.get("message_id")
            or (inner.get("id") if inner else None)
            or (inner.get("messageId") if inner else None)
            or (payload.get("data", {}).get("id") if isinstance(payload.get("data"), dict) else None)
        )

        # ack level may be top-level or nested inside payload/data (real shape).
        ack_raw = payload.get("ack")
        if ack_raw is None and inner:
            ack_raw = inner.get("ack")
        if ack_raw is None and isinstance(payload.get("data"), dict):
            ack_raw = payload["data"].get("ack")

        # Duplicate detection. A distinct event_id is authoritative; when the
        # provider only sends a message id, dedup on the full (message, type,
        # ack) tuple so sent -> delivered -> read on the SAME message are not
        # collapsed into one event and silently dropped.
        dedup_key = event_id
        if dedup_key is None and provider_message_id:
            dedup_key = f"{provider_message_id}|{event_type}|{ack_raw}"
        if dedup_key and self.events.exists(dedup_key):
            return True

        # Find recipient by provider_message_id (from attempts).
        recipient_id = None
        job_id = None
        if provider_message_id:
            recipient_id = self._recipient_by_provider_id(provider_message_id)
            if recipient_id:
                rec = self.recipients.get_by_id(recipient_id)
                job_id = rec.job_id if rec else None

        event = WebhookEvent(
            event_id=dedup_key,
            event_type=event_type,
            provider_message_id=provider_message_id,
            recipient_id=recipient_id,
            job_id=job_id,
            payload=redact_payload(payload),
            processed=False,
        )
        self.events.create(event)

        # Map to status if we found the recipient and have a known event type.
        if recipient_id and event_type:
            # Handle ack levels: OpenWA sends message.ack with ack field 0..3
            et_lower = str(event_type).lower()
            raw_ack = ack_raw
            new_status = _EVENT_STATUS_MAP.get(et_lower)
            # refine ack: 2=delivered, 3=read, 1=sent
            if et_lower == "message.ack" and raw_ack is not None:
                try:
                    ack = int(raw_ack)
                except (ValueError, TypeError):
                    ack = None
                if ack == 3:
                    new_status = RecipientStatus.READ.value
                elif ack == 2:
                    new_status = RecipientStatus.DELIVERED.value
                elif ack == 1:
                    new_status = RecipientStatus.SENT.value
                elif ack == 0:
                    new_status = RecipientStatus.SENT.value
            if new_status:
                rec = self.recipients.get_by_id(recipient_id)
                if rec and _is_webhook_transition_allowed(rec.status, new_status):
                    self.recipients.update_status(rec, new_status)
                    event.processed = True
            else:
                logger.warning("unknown event type: %s", event_type)
        else:
            logger.info("webhook event unmatched: id=%s type=%s", event_id, event_type)

        self.session.commit()
        return False

    def _recipient_by_provider_id(self, provider_message_id: str) -> int | None:
        # Search attempts for the provider id, return latest matching recipient.
        from sqlalchemy import select

        from src.domain.models import SendAttempt

        row = self.session.scalar(
            select(SendAttempt)
            .where(SendAttempt.provider_message_id == provider_message_id)
            .order_by(SendAttempt.created_at.desc())
            .limit(1)
        )
        return row.recipient_id if row else None


class ReconciliationService:
    """Periodically fetch status for 'sending'/'unknown' recipients."""

    def __init__(self, session: Session, settings: Settings, client):
        self.session = session
        self.settings = settings
        self.client = client
        self.recipients = RecipientRepository(session)
        self.attempts = AttemptRepository(session)
        self.audit = AuditRepository(session)

    def run(self) -> int:
        """Reconcile all stuck recipients; returns number updated."""
        updated = 0
        for rec in self.recipients.stale_active_recipients():
            provider_id = None
            for a in self.attempts.list_for_recipient(rec.id):
                if a.provider_message_id:
                    provider_id = a.provider_message_id
                    break
            if not provider_id:
                continue
            data = self.client.get_message_status(provider_id)
            if not data:
                continue
            status = data.get("status")
            if status in ("sent", "delivered", "read", "failed"):
                mapped = _EVENT_STATUS_MAP.get(status, status)
                self.recipients.update_status(rec, mapped)
                updated += 1
        self.session.commit()
        return updated
