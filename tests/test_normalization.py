from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import pytest

from portfolio_pipeline_produtos.normalization import (
    collapse_spaces,
    fold_text,
    normalize_identifier,
    normalize_value,
    parse_boolean,
    parse_date,
    parse_datetime,
    parse_decimal,
    values_equivalent,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  Produto   Alfa ", "Produto Alfa"),
        ("", ""),
        (None, ""),
        ("Casa", "Casa"),
    ],
)
def test_collapse_spaces(raw, expected):
    assert collapse_spaces(raw) == expected


def test_fold_text_removes_case_and_accents():
    assert fold_text("  Acessórios  ") == "acessorios"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("A001", "A001"),
        (" a-001 ", "A001"),
        ("A_001", "A001"),
        ("0007", "0007"),
    ],
)
def test_identifier_normalization(raw, expected):
    assert normalize_identifier(raw) == expected


@pytest.mark.parametrize("raw", ["", None, "A/001", "A.001", "A@1"])
def test_identifier_rejects_invalid(raw):
    if raw in ("", None):
        assert normalize_identifier(raw) == ""
    else:
        with pytest.raises(ValueError):
            normalize_identifier(raw)


@pytest.mark.parametrize("raw", [True, "true", "SIM", "1", "yes"])
def test_boolean_true(raw):
    assert parse_boolean(raw) is True


@pytest.mark.parametrize("raw", [False, "false", "não", "0", "no"])
def test_boolean_false(raw):
    assert parse_boolean(raw) is False


@pytest.mark.parametrize("raw", ["talvez", 2, None, ""])
def test_boolean_rejects_unknown(raw):
    with pytest.raises(ValueError):
        parse_boolean(raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1234", Decimal("1234")),
        ("1234.56", Decimal("1234.56")),
        ("1234,56", Decimal("1234.56")),
        (12, Decimal("12")),
        (Decimal("2.50"), Decimal("2.50")),
        (1.25, Decimal("1.25")),
    ],
)
def test_decimal_convention(raw, expected):
    assert parse_decimal(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["1.234,56", "1,234.56", "1,234,56", True, float("nan"), float("inf"), "-1", "x"],
)
def test_decimal_rejects_ambiguous_or_invalid(raw):
    with pytest.raises(ValueError):
        parse_decimal(raw)


def test_decimal_can_allow_negative_for_generic_use():
    assert parse_decimal("-1", nonnegative=False) == Decimal("-1")


def test_date_and_datetime_iso():
    assert parse_date("2026-03-31") == date(2026, 3, 31)
    assert parse_datetime("2026-03-31T10:30:00") == datetime(2026, 3, 31, 10, 30)


@pytest.mark.parametrize("raw", ["31/03/2026", "invalid", ""])
def test_date_rejects_non_iso(raw):
    with pytest.raises(ValueError):
        parse_date(raw)


def test_enum_normalization():
    assert normalize_value(" un ", "enum", allowed_values=("UN", "CX")) == "UN"


def test_enum_rejects_unknown():
    with pytest.raises(ValueError):
        normalize_value("PC", "enum", allowed_values=("UN", "CX"))


def test_decimal_equivalence_with_tolerance():
    assert values_equivalent(Decimal("1.00"), Decimal("1.04"), Decimal("0.05"))
    assert not values_equivalent(Decimal("1.00"), Decimal("1.06"), Decimal("0.05"))


def test_text_equivalence_is_accent_and_case_insensitive():
    assert values_equivalent("Acessórios", "acessorios")

