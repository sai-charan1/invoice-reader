from __future__ import annotations

import pytest

from freight_invoice_reader.parse.dates import normalize_date
from freight_invoice_reader.parse.money import parse_money


@pytest.mark.parametrize(
    ("s", "iso"),
    [
        ("12/04/2026", "2026-12-04"),
        ("Dec 4, 2026", "2026-12-04"),
        ("2026-12-04", "2026-12-04"),
        ("4-Dec-2026", "2026-12-04"),
        ("12/4/26", "2026-12-04"),
        ("not a date", "not a date"),
    ],
)
def test_dates(s: str, iso: str) -> None:
    assert normalize_date(s) == iso


def test_numeric_dates_are_month_first() -> None:
    assert normalize_date("01/03/2027") == "2027-01-03"


@pytest.mark.parametrize(
    ("s", "v"),
    [
        ("$1,832.50", 1832.50),
        ("(45.00)", -45.00),
        ("-12.10", -12.10),
        ("  $ 9.99 ", 9.99),
    ],
)
def test_money(s: str, v: float) -> None:
    assert parse_money(s) == v


def test_money_without_digits() -> None:
    assert parse_money("n/a") is None
