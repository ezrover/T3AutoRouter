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


def check_valid(coupon, today):
    if coupon.expires is not None and today > coupon.expires:
        raise CouponError(f"coupon expired: {coupon.code}")


def discount_for(coupon, lines):
    eligible = sum(p.price_cents * q for p, q in lines
                   if coupon.category is None or p.category == coupon.category)
    if eligible < coupon.min_subtotal_cents:
        return 0
    if coupon.kind == "percent":
        return (2 * eligible * coupon.value + 100) // 200
    if coupon.kind == "fixed":
        return min(coupon.value, eligible)
    raise CouponError(f"bad coupon kind: {coupon.kind}")
