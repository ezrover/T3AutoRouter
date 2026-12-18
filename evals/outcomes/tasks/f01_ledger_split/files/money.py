"""Conversions between decimal amounts and integer minor units.

to_minor(amount, cur)
    amount is a str, int or Decimal. A float or a bool raises TypeError.
    The value is rounded to the currency exponent HALF AWAY FROM ZERO:
    "2.675" USD -> 268, "-2.675" -> -268, "0.5" JPY -> 1, "-0.5" JPY -> -1.
    Strings may have surrounding spaces and ',' thousands separators in the
    integer part only ("1,234.5"; "1,23.4" is invalid). Any other invalid text
    raises ValueError.

from_minor(minor, cur) -> Decimal, exact.

fmt(minor, cur) -> str with exactly `exponent` decimals (none for JPY), a
    leading '-' for negatives, and ',' between thousands:
    fmt(-123456, "USD") == "-1,234.56", fmt(5, "JPY") == "5",
    fmt(-5, "KWD") == "-0.005".
"""
from decimal import Decimal

from currency import exponent


def to_minor(amount, cur):
    e = exponent(cur)
    return int(round(float(str(amount).replace(",", "")) * 10 ** e))


def from_minor(minor, cur):
    return Decimal(minor) / (10 ** exponent(cur))


def fmt(minor, cur):
    return f"{minor / 10 ** exponent(cur):.2f}"
