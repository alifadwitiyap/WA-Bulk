"""Responsible sending guard: rate limiting, jitter, batch size, failure cooldown, kill switch.

Operational control, not a bypass of Meta/WhatsApp protections.
"""
from __future__ import annotations

import random
import threading
import time
from collections import deque

from src.config.settings import Settings


class RateLimiter:
    """Thread-safe sliding-window rate limiter for per-minute/hour/day limits."""

    def __init__(self, per_minute: int, per_hour: int, per_day: int):
        self._per_minute = per_minute
        self._per_hour = per_hour
        self._per_day = per_day
        self._timestamps: deque[float] = deque()
        self._lock = threading.Lock()

    def _prune(self, now: float) -> None:
        while self._timestamps and self._timestamps[0] <= now - 86400:
            self._timestamps.popleft()

    def _count_since(self, now: float, window: float) -> int:
        cutoff = now - window
        return sum(1 for t in self._timestamps if t > cutoff)

    def acquire(self) -> float:
        """Block until within limits; returns the wait time in seconds (0 if free).

        Enforces minute/hour/day caps in a sliding window. This is a blocking
        acquire for simplicity — worker calls it before each send.
        """
        while True:
            now = time.time()
            with self._lock:
                self._prune(now)
                in_minute = self._count_since(now, 60)
                in_hour = self._count_since(now, 3600)
                in_day = len(self._timestamps)
                if (
                    in_minute < self._per_minute
                    and in_hour < self._per_hour
                    and in_day < self._per_day
                ):
                    self._timestamps.append(now)
                    return 0.0
                # compute wait to next allowed
                wait = self._next_free_slot(now, in_minute, in_hour, in_day)
            time.sleep(max(0.0, min(wait, 60.0)))

    def _next_free_slot(self, now: float, in_minute: int, in_hour: int, in_day: int) -> float:
        candidates = []
        if in_day >= self._per_day and self._timestamps:
            candidates.append(self._timestamps[0] + 86400 - now)
        if in_minute >= self._per_minute:
            idx = max(0, len(self._timestamps) - self._per_minute)
            candidates.append(self._timestamps[idx] + 60 - now)
        if in_hour >= self._per_hour:
            idx = max(0, len(self._timestamps) - self._per_hour)
            candidates.append(self._timestamps[idx] + 3600 - now)
        return min(candidates) if candidates else 1.0


class SendingGuard:
    """Aggregates all guard behaviors used by the worker before each send."""

    def __init__(self, settings: Settings, session_factory=None):
        self._settings = settings
        self._session_factory = session_factory
        self._limiter = RateLimiter(
            settings.max_messages_per_minute,
            settings.max_messages_per_hour,
            settings.max_messages_per_day,
        )
        self._rng = random.SystemRandom()
        self._last_reload = 0.0
        self._reload_interval = 5.0  # seconds; avoids a DB read per recipient
        self._lock = threading.Lock()

    # --- hot-reload of guard knobs -------------------------------------
    def _reload_from_db(self) -> None:
        """Re-read guard/rate-limit knobs from AppConfig (throttled).

        The Settings page writes these to the DB, but the worker boots with an
        env snapshot and would otherwise never see the change. Called from the
        worker loop so edits take effect without a restart.
        """
        if self._session_factory is None:
            return
        now = time.time()
        if now - self._last_reload < self._reload_interval:
            return
        self._last_reload = now
        session = self._session_factory()
        try:
            from src.repositories.repositories import ConfigRepository

            cfg = ConfigRepository(session)
            int_fields = (
                "max_messages_per_minute",
                "max_messages_per_hour",
                "max_messages_per_day",
                "min_delay_seconds",
                "max_delay_seconds",
                "batch_size",
                "cooldown_after_consecutive_failures",
                "cooldown_seconds",
                "max_retries",
                "retry_backoff_seconds",
            )
            for field in int_fields:
                row = cfg.get(field)
                if row and row.config_value is not None and row.config_value.strip():
                    try:
                        setattr(self._settings, field, int(row.config_value.strip()))
                    except (TypeError, ValueError):
                        continue
            # Rebuild the limiter with the fresh per-minute/hour/day caps.
            self._limiter = RateLimiter(
                self._settings.max_messages_per_minute,
                self._settings.max_messages_per_hour,
                self._settings.max_messages_per_day,
            )
        finally:
            session.close()

    def _get_kill_switch_from_db(self) -> bool:
        """Read kill_switch_enabled from AppConfig table."""
        if self._session_factory is None:
            return False
        session = self._session_factory()
        try:
            from src.repositories.repositories import ConfigRepository
            cfg = ConfigRepository(session)
            row = cfg.get("kill_switch_enabled")
            if row and row.config_value is not None:
                return row.config_value.strip().lower() in ("true", "1", "yes", "on")
            return False
        finally:
            session.close()

    def _get_working_hours_enabled_from_db(self) -> bool | None:
        """Read working_hours_enabled from AppConfig table. None if no row.

        Settings page can flip WH without worker restart. Returns None when
        the row is missing so callers can fall back to env-based Settings.
        """
        if self._session_factory is None:
            return None
        session = self._session_factory()
        try:
            from src.repositories.repositories import ConfigRepository
            cfg = ConfigRepository(session)
            row = cfg.get("working_hours_enabled")
            if row and row.config_value is not None:
                return row.config_value.strip().lower() in ("true", "1", "yes", "on")
            return None
        finally:
            session.close()

    @property
    def kill_switch_enabled(self) -> bool:
        # Kill switch is controlled via AppConfig (DB) at runtime; env fallback.
        return self._get_kill_switch_from_db()

    @property
    def working_hours_enabled(self) -> bool:
        """Hot-reload working_hours_enabled from DB; env fallback when no row."""
        db_value = self._get_working_hours_enabled_from_db()
        if db_value is not None:
            return db_value
        return bool(self._settings.working_hours_enabled)

    def wait_for_slot(self) -> None:
        """Block until a send slot is available (rate limit)."""
        self._reload_from_db()
        self._limiter.acquire()

    def random_delay(self) -> None:
        """Sleep a random interval within [min_delay_seconds, max_delay_seconds]."""
        self._reload_from_db()
        lo = self._settings.min_delay_seconds
        hi = self._settings.max_delay_seconds
        if hi < lo:
            hi = lo
        delay = self._rng.uniform(lo, hi) if hi > lo else float(lo)
        time.sleep(delay)

    def batch_size(self) -> int:
        self._reload_from_db()
        return max(1, self._settings.batch_size)


class BatteryCounter:
    """Tracks consecutive failures per job for cooldown."""

    def __init__(self, cooldown_threshold: int, cooldown_seconds: int):
        self.threshold = cooldown_threshold
        self.cooldown_seconds = cooldown_seconds
        self._failures: dict[int, tuple[int, float]] = {}  # job_id -> (count, last_fail_ts)
        self._cooldown_until: dict[int, float] = {}

    def record_success(self, job_id: int) -> None:
        self._failures.pop(job_id, None)

    def record_failure(self, job_id: int) -> bool:
        """Increment failure count; returns True if cooldown threshold reached."""
        now = time.time()
        count, _ = self._failures.get(job_id, (0, 0.0))
        count += 1
        self._failures[job_id] = (count, now)
        if count >= self.threshold:
            self._cooldown_until[job_id] = now + self.cooldown_seconds
            return True
        return False

    def in_cooldown(self, job_id: int) -> bool:
        until = self._cooldown_until.get(job_id)
        if until is None:
            return False
        if time.time() >= until:
            self._cooldown_until.pop(job_id, None)
            self._failures.pop(job_id, None)
            return False
        return True

    def reset(self, job_id: int) -> None:
        self._failures.pop(job_id, None)
        self._cooldown_until.pop(job_id, None)
