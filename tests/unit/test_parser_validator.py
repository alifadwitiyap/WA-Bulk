"""Parser + validator tests (E3.T1, T4, T5)."""
import io

import pandas as pd

from src.services.parser import parse_file
from src.services.validator import ImportValidator


def _csv_bytes(rows: list[dict]) -> bytes:
    df = pd.DataFrame(rows)
    return df.to_csv(index=False).encode("utf-8")


def _xlsx_bytes(rows: list[dict]) -> bytes:
    import openpyxl

    df = pd.DataFrame(rows)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(list(df.columns))
    for _, r in df.iterrows():
        ws.append(list(r.values))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_parse_csv():
    content = _csv_bytes(
        [
            {"phone_number": "081234567890", "message": "hi", "send_at": ""},
            {"phone_number": "081234567891", "message": "yo", "send_at": ""},
        ]
    )
    result = parse_file("test.csv", content)
    assert result.row_count == 2
    assert "phone_number" in result.headers


def test_parse_xlsx():
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["phone_number", "message"])
    ws.append(["081234567890", "hi"])
    buf = io.BytesIO()
    wb.save(buf)
    result = parse_file("test.xlsx", buf.getvalue())
    assert result.row_count == 1


def test_parse_unsupported():
    try:
        parse_file("test.txt", b"x")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_validator_happy_path(settings):
    parsed = parse_file(
        "t.csv",
        _csv_bytes(
            [
                {"phone_number": "081234567890", "message": "hi", "send_at": ""},
                {"phone_number": "081234567891", "message": "yo", "send_at": ""},
            ]
        ),
    )
    summary = ImportValidator(settings).validate(parsed)
    assert summary.valid_count == 2
    assert summary.invalid_count == 0
    assert summary.ad_hoc_count == 2


def test_validator_dedup(settings):
    parsed = parse_file(
        "t.csv",
        _csv_bytes(
            [
                {"phone_number": "081234567890", "message": "hi", "send_at": ""},
                {"phone_number": "081234567890", "message": "hi", "send_at": ""},
            ]
        ),
    )
    summary = ImportValidator(settings).validate(parsed)
    assert summary.valid_count == 1
    assert summary.invalid_count == 1  # duplicate flagged


def test_validator_missing_column(settings):
    parsed = parse_file("t.csv", _csv_bytes([{"phone": "0812", "message": "x"}]))
    summary = ImportValidator(settings).validate(parsed)
    assert summary.valid_count == 0
    assert any("missing required column" in e.reason for e in summary.errors)


def test_validator_invalid_phone(settings):
    parsed = parse_file(
        "t.csv", _csv_bytes([{"phone_number": "abc", "message": "hi", "send_at": ""}])
    )
    summary = ImportValidator(settings).validate(parsed)
    assert summary.valid_count == 0
    assert summary.invalid_count == 1


def test_validator_empty_message(settings):
    parsed = parse_file(
        "t.csv", _csv_bytes([{"phone_number": "081234567890", "message": "", "send_at": ""}])
    )
    summary = ImportValidator(settings).validate(parsed)
    assert summary.invalid_count == 1


def test_validator_scheduled_vs_adhoc(settings):
    parsed = parse_file(
        "t.csv",
        _csv_bytes(
            [
                {"phone_number": "081234567890", "message": "hi", "send_at": ""},
                {"phone_number": "081234567891", "message": "yo", "send_at": "2026-09-01 10:00"},
            ]
        ),
    )
    summary = ImportValidator(settings).validate(parsed)
    assert summary.ad_hoc_count == 1
    assert summary.scheduled_count == 1


# WA-Bulk Issue #22: same phone with different messages used to slip
# through the dedup logic. The validator now flags this as a soft warning
# so the user can decide to merge or drop. Rows remain valid (different
# messages to the same number is legitimate for multi-template campaigns).
# The warning is surfaced via `summary.warnings` — NOT `summary.errors` —
# so it never inflates invalid_count or poisons the job's final status.
def test_validator_phone_dedup_warning(settings):
    parsed = parse_file(
        "t.csv",
        _csv_bytes(
            [
                {"phone_number": "081234567890", "message": "hi", "send_at": ""},
                # Same phone, DIFFERENT message — should warn but not block.
                {"phone_number": "081234567890", "message": "yo", "send_at": ""},
            ]
        ),
    )
    summary = ImportValidator(settings).validate(parsed)
    assert summary.valid_count == 2  # both rows valid
    assert summary.invalid_count == 0  # a soft warning is not a hard error
    assert len(summary.warnings) == 1
    assert any("juga ada di baris" in e.reason for e in summary.warnings)


# WA-Bulk Issue #11: empty CSV should produce a friendly Indonesian
# error, not the raw pandas exception.
def test_parse_empty_csv_friendly():
    try:
        parse_file("empty.csv", b"")
    except ValueError as exc:
        msg = str(exc)
        assert "kosong" in msg.lower() or "header" in msg.lower(), f"expected friendly msg, got: {msg}"
        return
    raise AssertionError("expected ValueError for empty CSV")


# WA-Bulk Issue #10: a file with HTML/garbage as a single column should
# not be parseable as a valid CSV (parser raises) or should be caught
# by the upload page's pre-validator (missing phone_number column).
def test_parse_html_disguised_as_csv():
    content = b"<html><script>alert(1)</script></html>\n"
    parsed = parse_file("evil.csv", content)
    # pandas read_csv will treat the single line as the header
    # → row_count=0, headers=["<html>...</html>"]. The validator
    # downstream should catch missing required columns.
    assert parsed.row_count == 0
    assert len(parsed.headers) >= 1
    summary = ImportValidator(__import__("src.config.settings", fromlist=["load_settings"]).load_settings()).validate(parsed)
    assert summary.valid_count == 0
    assert any("missing required column" in e.reason for e in summary.errors)
