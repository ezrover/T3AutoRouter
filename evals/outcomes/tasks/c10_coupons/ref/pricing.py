from dataclasses import dataclass
from datetime import date

import coupons

TAX_BPS = 825  # 8.25 %


@dataclass(frozen=True)
class Totals:
    subtotal: int
    discount: int
    tax: int
    total: int


def _half_up_div(numerator, denominator):
    return (2 * numerator + denominator) // (2 * denominator)


def compute_totals(cart, today=None):
    today = today or date.today()
    lines = cart.lines()
    subtotal = sum(p.price_cents * q for p, q in lines)
    discount = 0
    code = getattr(cart, "coupon_code", None)
    if code is not None:
        coupon = coupons.lookup(code)
        coupons.check_valid(coupon, today)
        discount = coupons.discount_for(coupon, lines)
    tax = _half_up_div((subtotal - discount) * TAX_BPS, 10000)
    return Totals(subtotal, discount, tax, subtotal - discount + tax)
