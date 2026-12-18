from dataclasses import dataclass
from pricing import compute_totals


@dataclass(frozen=True)
class Order:
    lines: tuple      # (sku, name, qty, unit_cents)
    totals: object
    coupon_code: object = None


def money(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}${cents // 100}.{cents % 100:02d}"


def place_order(cart, today=None):
    lines = cart.lines()
    if not lines:
        raise ValueError("cart is empty")
    totals = compute_totals(cart, today)
    return Order(
        lines=tuple((p.sku, p.name, q, p.price_cents) for p, q in lines),
        totals=totals,
        coupon_code=getattr(cart, "coupon_code", None),
    )


def render_receipt(order):
    out = []
    for _sku, name, qty, unit in order.lines:
        out.append(f"{qty} x {name} @ {money(unit)} = {money(unit * qty)}")
    t = order.totals
    out.append(f"Subtotal: {money(t.subtotal)}")
    if t.discount > 0:
        out.append(f"Discount ({order.coupon_code}): -{money(t.discount)}")
    out.append(f"Tax: {money(t.tax)}")
    out.append(f"Total: {money(t.total)}")
    return "\n".join(out)
