"""send_at parsing & validation.

Handles ISO 8601, common "YYYY-MM-DD HH:MM", and Excel serial dates. Converts to
timezone-aware UTC for storage (Section 13: store UTC).
"""
from __future__ import annotations

import zoneinfo
from datetime import datetime, timezone

from src.config.settings import Settings


def _parse_excel_serial(value: float) -> datetime:
    """Convert an Excel serial date number to a naive datetime.

    Excel's serial epoch is effectively 1899-12-30: serial 1 = 1900-01-01,
    serial 44927 = 2023-01-01. Using that epoch already absorbs Excel's
    incorrect 1900 leap-year treatment for all real-world dates, so no
    additional +1 day compensation is applied (an earlier version added one
    for serial >= 61 and shifted every date a day late).
    """
    from datetime import timedelta

    base = datetime(1899, 12, 30)  # Excel epoch (already encodes the 1900 bug)
    try:
        return base + timedelta(days=float(value))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"invalid Excel serial date: {value!r}") from exc


def parse_send_at(value, settings: Settings | None = None) -> datetime:
    """Parse a send_at value into a timezone-aware UTC datetime.

    Accepts:
      - datetime (already parsed)
      - "YYYY-MM-DD HH:MM[:SS]"
      - "YYYY-MM-DDTHH:MM:SS[+offset]"
      - Excel serial date (int/float)

    Raises ValueError if unparseable.
    """
    if value is None or value == "":
        raise ValueError("send_at is empty")

    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        dt = _parse_excel_serial(value)
    else:
        s = str(value).strip()
        normalized = s.replace("T", " ")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(normalized[:19], fmt)
                break
            except ValueError:
                continue
        else:
            # try ISO 8601 with offset
            try:
                dt = datetime.fromisoformat(s)
            except ValueError as exc:
                raise ValueError(f"unparseable send_at: {s!r}") from exc

    tz_name = settings.app_timezone if settings else "Asia/Jakarta"
    tz = zoneinfo.ZoneInfo(tz_name)

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    # store in UTC
    return dt.astimezone(timezone.utc)
