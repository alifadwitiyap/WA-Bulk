"""Working-hours logic (E11.T3).

Why: restrict sending to configured active hours/days; schedules respect the window
(Section 10 F4). Default is 24/7 (enabled=False).
"""
from __future__ import annotations

import zoneinfo
from datetime import datetime, time, timezone

from src.config.settings import Settings


def is_within_working_hours(
    dt: datetime, settings: Settings, *, enabled: bool | None = None
) -> bool:
    """Return True if dt falls within the configured working window.

    Args:
        dt: timezone-aware datetime (typically UTC internally).
        settings: config with working_hours_* fields.
        enabled: explicit override for working_hours_enabled. If None, the
            function reads ``settings.working_hours_enabled`` (env-backed).
            Pass the hot-reloaded DB value when calling from the worker so
            Settings page edits take effect without restart.

    Default is 24/7 (enabled=False) per Section 14.
    """
    if enabled is None:
        enabled = settings.working_hours_enabled
    if not enabled:
        return True

    tz = zoneinfo.ZoneInfo(settings.app_timezone)
    local = dt.astimezone(tz)

    day_abbr = local.strftime("%a").lower()  # 'mon', 'tue', ...
    if day_abbr not in settings.working_days_list:
        return False

    start = _parse_time(settings.working_hours_start)
    end = _parse_time(settings.working_hours_end)
    current = local.time()

    if start <= end:
        return start <= current <= end
    # overnight window e.g. 22:00 - 06:00
    return current >= start or current <= end


def next_working_time(
    dt: datetime, settings: Settings, *, enabled: bool | None = None
) -> datetime:
    """Return the next time at/after dt that is within working hours.

    Used to defer overdue scheduled messages to the next window.
    The `enabled` kwarg mirrors `is_within_working_hours` so callers can pass
    the hot-reloaded DB value and avoid the env fallback in Settings.
    """
    if enabled is None:
        enabled = settings.working_hours_enabled
    if not enabled:
        return dt

    tz = zoneinfo.ZoneInfo(settings.app_timezone)
    local = dt.astimezone(tz)
    start = _parse_time(settings.working_hours_start)

    candidate = local
    for _ in range(8):  # look ahead up to a week
        day_abbr = candidate.strftime("%a").lower()
        if day_abbr in settings.working_days_list and is_within_working_hours(
            candidate, settings, enabled=enabled
        ):
            return candidate.astimezone(timezone.utc)
        # advance to next day's start
        candidate = candidate.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
        candidate = candidate + __import__("datetime").timedelta(days=1)
        # reset to start of that day's window
        candidate = candidate.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)

    # Fallback: return original (should not happen with 24/7 default)
    return dt


def _parse_time(value: str) -> time:
    h, m = value.strip().split(":")
    return time(int(h), int(m))
