"""Volume pricing.

A price list is a list of (min_qty, unit_cents) sorted by min_qty ascending; the
first tier always has min_qty 1. VOLUME pricing: the unit price of the highest tier
whose min_qty is <= qty applies to ALL units (quantity 10 with a tier at 10 gets
that tier's price).

unit_price(tiers, qty) -> int cents. qty < 1 raises ValueError.
line_total(tiers, qty, discount_pct=0) -> int cents: unit_price * qty, then the
  discount: discount_pct (int 0..100, else ValueError) percent of the total,
  rounded half UP to a whole cent (12.5 -> 13, 0.5 -> 1), subtracted.
best_qty(tiers, budget_cents, max_qty=1000) -> the largest qty in 1..max_qty whose
  line_total (no discount) is <= budget_cents, or 0 if none. Note totals are not
  always increasing with qty (a bigger order can be cheaper).
"""


def unit_price(tiers, qty):
    if qty < 1:
        raise ValueError("qty must be >= 1")
    price = tiers[0][1]
    for min_qty, cents in tiers:
        if qty >= min_qty:
            price = cents
    return price


def line_total(tiers, qty, discount_pct=0):
    if not isinstance(discount_pct, int) or not 0 <= discount_pct <= 100:
        raise ValueError("discount_pct must be an int 0..100")
    total = unit_price(tiers, qty) * qty
    discount = (total * discount_pct * 2 + 100) // 200
    return total - discount


def best_qty(tiers, budget_cents, max_qty=1000):
    for qty in range(max_qty, 0, -1):
        if line_total(tiers, qty) <= budget_cents:
            return qty
    return 0
