"""Starts the worker/scheduler as a standalone process.

Usage: python -m src.scheduler.run_worker
"""
from __future__ import annotations

import logging

from src.config.db_settings import load_effective_settings
from src.config.settings import load_settings
from src.integrations.openwa_client import OpenWAClient
from src.repositories.database import get_session_factory, init_db
from src.scheduler.worker import RecoveryService, Scheduler, Worker
from src.services.guard import BatteryCounter, SendingGuard
from src.utils.logging import setup_logging

logger = logging.getLogger(__name__)


def main() -> None:
    settings = load_settings()
    init_db(settings)

    # Initialize structured logging
    setup_logging(log_level=settings.log_level, log_file="logs/app.log")

    session_factory = get_session_factory(settings)

    # Effective settings: DB overrides (token/session saved via Dashboard > Settings)
    # We create a small provider so worker always uses latest DB values
    def _eff():
        try:
            s = session_factory()
            try:
                return load_effective_settings(s)
            finally:
                s.close()
        except Exception:
            return load_settings()

    eff_settings = _eff()
    client = OpenWAClient(eff_settings)
    guard = SendingGuard(eff_settings, session_factory)
    battery = BatteryCounter(
        eff_settings.cooldown_after_consecutive_failures, eff_settings.cooldown_seconds
    )
    worker = Worker(eff_settings, client, guard, battery, session_factory=session_factory)
    scheduler = Scheduler(eff_settings, session_factory, worker)

    # Recovery on startup (Section 11).
    session = session_factory()
    try:
        RecoveryService(eff_settings, client, session_factory=session_factory).run(session)
    finally:
        session.close()

    scheduler.start()
    logger.info("WA-Bulk worker started. Press Ctrl+C to stop.")
    try:
        while True:
            import time

            time.sleep(1)
    except KeyboardInterrupt:
        scheduler.stop()
        logger.info("Worker stopped.")


if __name__ == "__main__":
    main()
