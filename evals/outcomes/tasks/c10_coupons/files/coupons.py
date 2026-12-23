from dataclasses import dataclass
from datetime import date
from typing import Optional


class CouponError(Exception):
    """Raised for unknown, expired or otherwise unusable coupons."""


@dataclass(frozen=True)
class Coupon:
    code: str
    kind: str                      # "percent" or "fixed"
    value: int                     # whole percent, or cents for "fixed"
    min_subtotal_cents: int = 0
    category: Optional[str] = None  # None means every category
    expires: Optional[date] = None  # valid through this date, inclusive


_REGISTRY = {}


def register(coupon):
    _REGISTRY[coupon.code] = coupon


def lookup(code):
    try:
        return _REGISTRY[code]
    except KeyError:
        raise CouponError(f"unknown coupon: {code}") from None


def clear():
    _REGISTRY.clear()
