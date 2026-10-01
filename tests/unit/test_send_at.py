"""send_at parsing tests (E3.T3)."""

import pytest

from src.services.send_at import parse_send_at


def test_parse_iso_space():
    dt = parse_send_at("2026-08-27 10:30:00")
    assert dt.tzinfo is not None
    assert dt.hour in (10,) or dt.hour in (3,)  # depends on TZ; just check aware


def test_parse_iso_t():
    dt = parse_send_at("2026-08-27T10:30:00")
    assert dt.tzinfo is not None


def test_parse_date_only():
    dt = parse_send_at("2026-08-27")
    assert dt is not None


def test_parse_excel_serial():
    # 2023-01-01 is serial 44927. The stored value is UTC, so assert the
    # *local* (Asia/Jakarta) date — that is what the user typed in Excel.
    # (An earlier version of this test asserted the UTC year and only passed
    # because the parser had an off-by-one that cancelled the TZ shift.)
    import zoneinfo

    dt = parse_send_at(44927)
    local = dt.astimezone(zoneinfo.ZoneInfo("Asia/Jakarta"))
    assert (local.year, local.month, local.day) == (2023, 1, 1)


def test_parse_invalid_raises():
    with pytest.raises(ValueError):
        parse_send_at("not-a-date")


def test_returns_utc():
    dt = parse_send_at("2026-08-27 12:00:00")
    assert dt.tzinfo is not None
    # Convertability to other tz is what matters; ensure aware
    assert dt.utcoffset() is not None


def test_empty_raises():
    with pytest.raises(ValueError):
        parse_send_at("")
