"""Phone number normalization & validation (E3.T2).

Why: WhatsApp requires E.164; Indonesian numbers are normalized to 62-prefix.
"""
from __future__ import annotations

import re

_NON_DIGIT = re.compile(r"\D+")


def normalize_phone_number(raw: str) -> str:
    """Normalize an Indonesian phone number to E.164 (62 prefix).

    Rules (from Section 8):
      - "0812..."   -> "62812..."
      - "+62812..." -> "62812..."
      - "62812..."  -> "62812..."
      - "812..."    -> "62812..."  (strip leading 0 is N/A here; handle bare 8)
    """
    if raw is None:
        raise ValueError("phone_number is empty")
    digits = _NON_DIGIT.sub("", str(raw))

    if not digits:
        raise ValueError("phone_number contains no digits")

    if digits.startswith("62") and len(digits) >= 10:
        return digits
    if digits.startswith("0"):
        digits = digits[1:]
    elif digits.startswith("+") is False and digits.startswith("62") is False and len(digits) >= 9:
        # bare local number without leading 0, e.g. "8123456789"
        digits = digits
    # after stripping leading 0, prepend country code 62
    if not digits.startswith("62"):
        digits = "62" + digits

    return digits


def is_valid_e164(phone: str) -> bool:
    """Validate E.164 format: 62 + 8-12 digits (Indonesian mobile range)."""
    if not phone:
        return False
    if not phone.isdigit():
        return False
    # Indonesian mobile: 62 followed by 8-13 digits (total 10-15)
    return re.fullmatch(r"62\d{8,13}", phone) is not None


def normalize_and_validate(raw: str) -> str:
    """Normalize then validate; raises ValueError with a clear reason on failure."""
    normalized = normalize_phone_number(raw)
    if not is_valid_e164(normalized):
        raise ValueError(f"invalid phone number format: {normalized!r}")
    return normalized
