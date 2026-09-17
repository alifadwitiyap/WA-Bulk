"""Excel/CSV file parser (E3.T1).

Why: read .xlsx (openpyxl) and .csv (pandas) into raw dict rows, tolerating basic
encoding/header differences.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import pandas


@dataclass
class ParseResult:
    rows: list[dict] = field(default_factory=list)
    headers: list[str] = field(default_factory=list)
    row_count: int = 0


SUPPORTED_EXTENSIONS = (".xlsx", ".csv")


def parse_file(filename: str, content: bytes) -> ParseResult:
    """Parse an uploaded file by name + bytes into raw rows.

    Args:
        filename: original filename (controls which parser is used via extension).
        content: raw file bytes.

    Returns:
        ParseResult with a list of raw dict rows (column -> value) and headers.

    Raises:
        ValueError: unsupported extension or unreadable content.
    """
    lower = filename.lower()
    if lower.endswith(".xlsx"):
        return _parse_xlsx(content)
    if lower.endswith(".csv"):
        return _parse_csv(content)
    raise ValueError(f"unsupported file type: {filename!r} (expected .xlsx or .csv)")


def _parse_xlsx(content: bytes) -> ParseResult:
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    try:
        headers = [str(h).strip().lower() if h is not None else "" for h in next(rows_iter)]
    except StopIteration:
        return ParseResult()
    return _rows_from(headers, rows_iter)


def _parse_csv(content: bytes) -> ParseResult:
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = content.decode(enc)
            df = pandas.read_csv(io.StringIO(text))
            headers = [str(h).strip().lower() for h in df.columns]
            return ParseResult(
                headers=headers,
                rows=df.to_dict(orient="records"),
                row_count=len(df),
            )
        except (UnicodeDecodeError, pandas.errors.ParserError):
            continue
        except pandas.errors.EmptyDataError:
            # WA-Bulk Issue #11: surface a friendly "file kosong" message
            # instead of letting the raw pandas exception ("No columns to
            # parse from file") leak to the UI.
            raise ValueError(
                "File CSV kosong — pastikan file berisi header dan minimal "
                "1 baris data. Cek juga encoding (UTF-8) dan delimiter (,)."
            ) from None
    raise ValueError("unable to decode CSV content")


def _rows_from(headers: list[str], rows_iter) -> ParseResult:
    rows: list[dict] = []
    for raw in rows_iter:
        if raw is None:
            continue
        if all(v is None or v == "" for v in raw):
            continue
        rows.append({headers[i]: raw[i] for i in range(len(headers)) if i < len(raw)})
        if len(raw) > len(headers):
            # extra cells beyond header count — store with generated names
            for j in range(len(headers), len(raw)):
                rows[-1][f"col_{j + 1}"] = raw[j]
    return ParseResult(rows=rows, headers=headers, row_count=len(rows))
