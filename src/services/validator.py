"""Validation & normalization orchestrator.

Turns parsed raw rows into normalized recipient records with a validation summary,
error report, and deduplication.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from src.config.settings import Settings
from src.services.parser import ParseResult
from src.services.phone import normalize_and_validate
from src.services.send_at import parse_send_at
from src.utils.idempotency import generate_idempotency_key


@dataclass
class ValidationError:
    row_index: int
    reason: str


@dataclass
class NormalizedRow:
    row_index: int
    phone_number: str
    message: str
    send_at: datetime | None
    name: str | None = None
    external_id: str | None = None
    idempotency_key: str | None = None


@dataclass
class ValidationSummary:
    total_rows: int
    valid_count: int
    invalid_count: int
    ad_hoc_count: int
    scheduled_count: int
    sample_rows: list[NormalizedRow] = field(default_factory=list)
    errors: list[ValidationError] = field(default_factory=list)
    warnings: list[ValidationError] = field(default_factory=list)
    normalized_rows: list[NormalizedRow] = field(default_factory=list)

    @property
    def duplicate_count(self) -> int:
        return self.total_rows - len(self._seen_keys) if hasattr(self, "_seen_keys") else 0


class ImportValidator:
    """Validate and normalize a parsed file into sendable recipients."""

    REQUIRED_COLUMNS = ("phone_number", "message")

    def __init__(self, settings: Settings):
        self.settings = settings

    def validate(self, parse_result: ParseResult, job_uuid: str = "") -> ValidationSummary:
        headers_lower = {h.lower() for h in parse_result.headers}

        # Missing required columns -> whole file invalid.
        missing = [c for c in self.REQUIRED_COLUMNS if c not in headers_lower]
        if missing:
            summary = ValidationSummary(
                total_rows=parse_result.row_count,
                valid_count=0,
                invalid_count=parse_result.row_count,
                ad_hoc_count=0,
                scheduled_count=0,
                errors=[ValidationError(0, f"missing required column(s): {', '.join(missing)}")],
            )
            return summary

        normalized: list[NormalizedRow] = []
        errors: list[ValidationError] = []
        warnings: list[ValidationError] = []
        seen_keys: set[str] = set()
        duplicate_indices: set[int] = set()
        # WA-Bulk Issue #22: same phone with different messages used to slip
        # through (validator only deduped phone+message+send_at). WhatsApp may
        # treat as spam and it inflates `total_recipients` vs the unique phone
        # set, producing the "sent > total" math violation (#3). Surface a
        # warning per duplicate so the user can choose to merge or drop.
        seen_phones: dict[str, int] = {}  # phone -> first row index that used it

        # Use provided job_uuid or generate a new one
        effective_job_uuid = job_uuid if job_uuid else str(uuid.uuid4())

        for idx, row in enumerate(parse_result.rows):
            phone_raw = row.get("phone_number")
            message_raw = row.get("message")
            send_at_raw = row.get("send_at")

            # 1. phone
            try:
                phone = normalize_and_validate(phone_raw)
            except ValueError as exc:
                errors.append(ValidationError(idx, str(exc)))
                continue

            # 2. message
            if message_raw is None or str(message_raw).strip() == "" or str(message_raw).strip().lower() == "nan":
                errors.append(ValidationError(idx, "message is empty"))
                continue
            message = str(message_raw).strip()

            # 3. send_at
            send_at = None
            try:
                if send_at_raw is not None and str(send_at_raw).strip() not in ("", "nan", "NaT", "None"):
                    send_at = parse_send_at(send_at_raw, self.settings)
            except ValueError as exc:
                errors.append(ValidationError(idx, f"send_at: {exc}"))
                continue

            # 4. idempotency + dedup (job_id + phone + message + send_at)
            key = generate_idempotency_key(effective_job_uuid, phone, message, send_at)
            if key in seen_keys:
                duplicate_indices.add(idx)
                errors.append(ValidationError(idx, "duplicate row (same phone+message+send_at)"))
                continue
            seen_keys.add(key)

            # 5. phone-only dedup (issue #22) — same phone with different message
            # is allowed but flagged as a soft warning so the user can see the
            # risk before clicking Buat Job. We do NOT block — different
            # messages to the same number are legitimate (e.g. multi-template
            # campaigns). The warning is shown in the upload summary.
            if phone in seen_phones:
                warnings.append(ValidationError(
                    idx,
                    f"phone {phone} juga ada di baris {seen_phones[phone] + 2} "
                    f"dengan pesan berbeda — WhatsApp bisa tandai spam. "
                    f"Pertimbangkan gabung atau hapus duplikat.",
                ))
            else:
                seen_phones[phone] = idx

            name = row.get("name") if "name" in headers_lower else None
            external_id = row.get("external_id") if "external_id" in headers_lower else None

            normalized.append(
                NormalizedRow(
                    row_index=idx,
                    phone_number=phone,
                    message=message,
                    send_at=send_at,
                    name=str(name) if name is not None else None,
                    external_id=str(external_id) if external_id is not None else None,
                    idempotency_key=key,
                )
            )

        ad_hoc = [r for r in normalized if r.send_at is None]
        scheduled = [r for r in normalized if r.send_at is not None]

        summary = ValidationSummary(
            total_rows=parse_result.row_count,
            valid_count=len(normalized),
            invalid_count=len(errors),
            ad_hoc_count=len(ad_hoc),
            scheduled_count=len(scheduled),
            sample_rows=normalized[:20],
            errors=errors,
            warnings=warnings,
            normalized_rows=normalized,
        )
        summary._seen_keys = seen_keys  # type: ignore[attr-defined]
        summary._job_uuid = effective_job_uuid  # Store for job creation
        return summary
