from dataclasses import dataclass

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
    subtotal = sum(p.price_cents * q for p, q in cart.lines())
    discount = 0
    tax = _half_up_div((subtotal - discount) * TAX_BPS, 10000)
    return Totals(subtotal, discount, tax, subtotal - discount + tax)
