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
