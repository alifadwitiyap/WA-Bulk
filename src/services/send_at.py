"""send_at parsing & validation (E3.T3).

Handles ISO 8601, common "YYYY-MM-DD HH:MM", and Excel serial dates. Converts to
timezone-aware UTC for storage (Section 13: store UTC).
"""
from __future__ import annotations

import zoneinfo
from datetime import datetime, timezone

from src.config.settings import Settings


def _parse_excel_serial(value: float) -> datetime:
    """Convert an Excel serial date number to a datetime (naive, system TZ ignored).

    Excel uses 1899-12-30 as epoch, but incorrectly treats 1900 as a leap year.
    For dates >= 1900-03-01 (serial >= 61), we add 1 day to compensate.
    """
    from datetime import timedelta

    base = datetime(1899, 12, 30)  # Excel epoch
    try:
        dt = base + timedelta(days=float(value))
        # Excel leap year bug: 1900 is not a leap year but Excel thinks it is
        # Serial 60 = 1900-02-28, Serial 61 = 1900-03-01 (should be 1900-02-29)
        # So for serial >= 61, add 1 day
        if float(value) >= 61:
            dt = dt + timedelta(days=1)
        return dt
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
