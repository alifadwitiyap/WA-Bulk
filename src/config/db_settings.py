"""DB-backed settings helpers — merge .env + AppConfig overrides."""
from __future__ import annotations

from src.config.settings import Settings, load_settings
from src.repositories.repositories import ConfigRepository


def load_effective_settings(session=None) -> Settings:
    """Load Settings from .env, then override with AppConfig DB values if present.

    Lets Dashboard Settings > OpenWA Connection save token/session without
    editing .env manually. DB values win over .env.
    """
    s = load_settings()
    if session is None:
        try:
            from src.repositories.database import get_session_factory, init_db

            init_db(s)
            factory = get_session_factory(s)
            sess = factory()
            try:
                _apply_db_overrides(s, sess)
            finally:
                sess.close()
        except Exception:
            pass
    else:
        _apply_db_overrides(s, session)
    return s


def _apply_db_overrides(s: Settings, session) -> None:
    try:
        cfg = ConfigRepository(session)
        mapping = {
            "openwa_api_token": "openwa_api_token",
            "openwa_session_id": "openwa_session_id",
            "openwa_base_url": "openwa_base_url",
            "webhook_secret": "webhook_secret",
            "webhook_public_url": "webhook_public_url",
            # Guard + Working Hours: hot-reload from DB so Settings page edits
            # take effect without worker restart. See WA-Bulk Guard Bypass 2026-09-03.
            "working_hours_enabled": "working_hours_enabled",
            "working_hours_start": "working_hours_start",
            "working_hours_end": "working_hours_end",
            "working_days": "working_days",
            # Guard/rate-limit knobs edited on the Settings page. Applied per
            # field via setattr so an unknown key can never abort the merge.
            "max_messages_per_minute": "max_messages_per_minute",
            "max_messages_per_hour": "max_messages_per_hour",
            "max_messages_per_day": "max_messages_per_day",
            "min_delay_seconds": "min_delay_seconds",
            "max_delay_seconds": "max_delay_seconds",
            "batch_size": "batch_size",
            "cooldown_after_consecutive_failures": "cooldown_after_consecutive_failures",
            "cooldown_seconds": "cooldown_seconds",
            "max_retries": "max_retries",
            "retry_backoff_seconds": "retry_backoff_seconds",
        }
        # Numeric guard fields are coerced with the target field's annotation so
        # a bad DB string is skipped instead of corrupting the Settings object.
        numeric = {
            "max_messages_per_minute", "max_messages_per_hour", "max_messages_per_day",
            "min_delay_seconds", "max_delay_seconds", "batch_size",
            "cooldown_after_consecutive_failures", "cooldown_seconds",
            "max_retries", "retry_backoff_seconds",
        }
        for attr, key in mapping.items():
            row = cfg.get(key)
            if not row or row.config_value is None or not row.config_value.strip():
                continue
            raw = row.config_value.strip()
            # Boolean normalization for known bool fields.
            if attr in {"working_hours_enabled"}:
                setattr(s, attr, raw.lower() in ("true", "1", "yes", "on"))
            elif attr in numeric:
                try:
                    setattr(s, attr, int(raw))
                except (TypeError, ValueError):
                    continue
            else:
                setattr(s, attr, raw)
    except Exception:
        pass
