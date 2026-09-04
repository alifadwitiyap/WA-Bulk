"""Timezone helpers — display UTC stored times as Asia/Jakarta (or app_timezone)."""
from __future__ import annotations

import zoneinfo
from datetime import datetime, timezone


def to_local(dt: datetime | None, tz_name: str = "Asia/Jakarta") -> datetime | None:
    """Convert a UTC-aware (or naive assumed UTC) datetime to local tz for display."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    try:
        tz = zoneinfo.ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc
    return dt.astimezone(tz)


def format_local(dt: datetime | None, tz_name: str = "Asia/Jakarta", fmt: str = "%d %b %Y %H:%M") -> str:
    """Format datetime in local timezone; fallback to '-' if None."""
    if dt is None:
        return "-"
    local = to_local(dt, tz_name)
    return local.strftime(fmt) if local else "-"
