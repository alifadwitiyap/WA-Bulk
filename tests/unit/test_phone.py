"""Phone normalization & validation tests (E3.T2)."""
import pytest

from src.services.phone import (
    is_valid_e164,
    normalize_and_validate,
    normalize_phone_number,
)


def test_normalize_leading_zero():
    assert normalize_phone_number("081234567890") == "6281234567890"


def test_normalize_plus_prefix():
    assert normalize_phone_number("+6281234567890") == "6281234567890"


def test_normalize_already_62():
    assert normalize_phone_number("6281234567890") == "6281234567890"


def test_normalize_with_spaces_and_dashes():
    assert normalize_phone_number("0812-3456-7890") == "6281234567890"


def test_normalize_bare_local():
    assert normalize_phone_number("81234567890") == "6281234567890"


def test_empty_raises():
    with pytest.raises(ValueError):
        normalize_phone_number("")


def test_non_digit_raises():
    with pytest.raises(ValueError):
        normalize_phone_number("abc")


def test_is_valid_e164():
    assert is_valid_e164("6281234567890") is True
    assert is_valid_e164("12345") is False
    assert is_valid_e164("62abc") is False


def test_normalize_and_validate_ok():
    assert normalize_and_validate("0812 3456 7890") == "6281234567890"


def test_normalize_and_validate_rejects_short():
    with pytest.raises(ValueError):
        normalize_and_validate("081")
