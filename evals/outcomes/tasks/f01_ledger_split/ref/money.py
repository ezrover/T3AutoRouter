"""Conversions between decimal amounts and integer minor units (see starter docstring)."""
import re
from decimal import ROUND_HALF_UP, Decimal

from currency import exponent

_NUM = re.compile(r"^[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d*)?$|^[+-]?\.\d+$")


def round_half_away(d):
    return int(d.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def to_minor(amount, cur):
    e = exponent(cur)
    if isinstance(amount, (bool, float)):
        raise TypeError("amount must be str, int or Decimal")
    if isinstance(amount, str):
        t = amount.strip()
        if not _NUM.match(t):
            raise ValueError(f"bad amount: {amount!r}")
        d = Decimal(t.replace(",", ""))
    elif isinstance(amount, (int, Decimal)):
        d = Decimal(amount)
    else:
        raise TypeError("amount must be str, int or Decimal")
    return round_half_away(d.scaleb(e))


def from_minor(minor, cur):
    return Decimal(minor).scaleb(-exponent(cur))


def fmt(minor, cur):
    e = exponent(cur)
    sign = "-" if minor < 0 else ""
    digits = str(abs(minor)).rjust(e + 1, "0")
    whole, frac = digits[: len(digits) - e], digits[len(digits) - e:]
    whole = f"{int(whole):,}"
    return sign + whole + ("." + frac if e else "")
