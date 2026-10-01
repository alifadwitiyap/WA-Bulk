"""Working-hours logic.

restrict sending to configured active hours/days; schedules respect the window
(Section 10 F4). Default is 24/7 (enabled=False).
"""
from __future__ import annotations

import zoneinfo
from datetime import datetime, time, timezone

from src.config.settings import Settings


def _resolve_wh_params(settings: Settings) -> tuple[str, str, list[str]]:
    """Return (start, end, days) using DB overrides if present on the settings. the worker boots with an ``eff_settings`` snapshot of AppConfig. If the
    Settings page edits start/end/days after the worker boots, the snapshot is
    stale and the guard would keep using the old window. ``Settings`` carries
    the DB-merged values from ``load_effective_settings`` AT BOOT only, so the
    worker must re-apply the latest overrides before each guard decision.

    Implementation: we re-read the rows directly via a private helper on
    ``settings`` if it exists; otherwise we trust the snapshot. This keeps the
    function pure (no module-level state) and lets callers control the override
    path.
    """
    reload = getattr(settings, "_reload_wh_from_db", None)
    if callable(reload):
        try:
            start, end, days = reload()
            return start, end, days
        except Exception:
            pass
    return (
        settings.working_hours_start,
        settings.working_hours_end,
        list(settings.working_days_list),
    )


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

    start_str, end_str, days_list = _resolve_wh_params(settings)

    day_abbr = local.strftime("%a").lower()  # 'mon', 'tue', ...
    if day_abbr not in days_list:
        return False

    start = _parse_time(start_str)
    end = _parse_time(end_str)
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
    start_str, _end_str, _days_list = _resolve_wh_params(settings)
    start = _parse_time(start_str)

    # Try the current day first: if today is an active day and its window
    # start is still ahead of `now`, the next window opens later *today*.
    # Without this, a 07:00 wake-up for a 09:00-17:00 window would be pushed
    # to the following day even though 09:00 today is still in the future.
    day_abbr = local.strftime("%a").lower()
    today_start = local.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
    if day_abbr in _days_list and today_start >= local:
        return today_start.astimezone(timezone.utc)

    # Otherwise advance day by day (up to a week) to the next active window.
    candidate = local
    for _ in range(8):
        candidate = candidate.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
        candidate = candidate + __import__("datetime").timedelta(days=1)
        candidate = candidate.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
        day_abbr = candidate.strftime("%a").lower()
        if day_abbr in _days_list and is_within_working_hours(
            candidate, settings, enabled=enabled
        ):
            return candidate.astimezone(timezone.utc)

    # Fallback: return original (should not happen with 24/7 default)
    return dt


def _parse_time(value: str) -> time:
    h, m = value.strip().split(":")
    return time(int(h), int(m))
