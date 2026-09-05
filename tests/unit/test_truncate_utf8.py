"""UTF-8 safe truncation helper tests (UI/UX polish Phase 4)."""
from src.ui.common import truncate_utf8


def test_short_text_unchanged():
    assert truncate_utf8("halo", 42) == "halo"


def test_exact_length_unchanged():
    text = "x" * 42
    assert truncate_utf8(text, 42) == text


def test_truncates_with_ellipsis():
    text = "a" * 50
    result = truncate_utf8(text, 42)
    assert result.endswith("\u2026")
    assert len(result) <= 42 + len("\u2026")  # 42 cut + 1 ellipsis
    assert result.startswith("a" * 42)


def test_emoji_boundary_safe():
    # emoji 😀 = 1 Python char (4 UTF-8 bytes). If cut lands inside, we must not split.
    text = "Halo " + "\U0001F600" * 5 + " akhir"  # 6 chars base + 5 emoji = 11 visible chars
    result = truncate_utf8(text, 8)
    # Should be a valid string (no broken surrogate / replacement char)
    assert result.isprintable() or result.endswith("\u2026")
    assert result.endswith("\u2026")


def test_indonesian_text():
    text = "Halo Budi! Ini pesan bulk via WA-Bulk untuk promo spesial Ramadhan."
    result = truncate_utf8(text, 20)
    # text[:20] = "Halo Budi! Ini pesan" (chars 0-19), + ellipsis
    assert result == "Halo Budi! Ini pesan" + "\u2026"
    assert result.endswith("\u2026")


def test_empty_string():
    assert truncate_utf8("", 42) == ""


def test_no_ellipsis_when_not_truncated():
    assert truncate_utf8("short", 100) == "short"
