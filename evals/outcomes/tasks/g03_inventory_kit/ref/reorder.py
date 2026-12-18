"""Reorder planning. All arithmetic must be exact (integers, no floats).

reorder_qty(on_hand, daily_sales, lead_days, safety_days, pack=1) -> int
  daily_sales is a list of non-negative ints (units sold per recent day).
  Demand over the cover period = ceil(sum(daily_sales) * (lead_days + safety_days)
  / len(daily_sales)); with no sales history (empty list) it is 0.
  need = demand - on_hand. If need <= 0 the result is 0, else need rounded UP to a
  multiple of pack.
  ValueError: on_hand, lead_days or safety_days negative, any sale negative, pack < 1.

days_of_cover(on_hand, daily_sales) -> int or None
  Whole days the stock lasts at the average rate: floor(on_hand * len / sum).
  None when there are no sales (empty list or all zero). Same negative-value checks.

plan(items) -> list of (sku, qty)
  items: list of dicts with keys sku, on_hand, daily_sales, lead_days, safety_days
  and optional pack (default 1). Result has only the items whose reorder_qty is above
  0, ordered by qty descending then sku ascending.
"""


def _check(on_hand, daily_sales):
    if on_hand < 0 or any(x < 0 for x in daily_sales):
        raise ValueError("negative value")


def reorder_qty(on_hand, daily_sales, lead_days, safety_days, pack=1):
    _check(on_hand, daily_sales)
    if lead_days < 0 or safety_days < 0 or pack < 1:
        raise ValueError("bad argument")
    if not daily_sales:
        return 0
    n = len(daily_sales)
    demand = -(-sum(daily_sales) * (lead_days + safety_days) // n)
    need = demand - on_hand
    if need <= 0:
        return 0
    return -(-need // pack) * pack


def days_of_cover(on_hand, daily_sales):
    _check(on_hand, daily_sales)
    total = sum(daily_sales)
    if total == 0:
        return None
    return on_hand * len(daily_sales) // total


def plan(items):
    out = []
    for it in items:
        q = reorder_qty(it["on_hand"], it["daily_sales"], it["lead_days"], it["safety_days"],
                        it.get("pack", 1))
        if q > 0:
            out.append((it["sku"], q))
    out.sort(key=lambda p: (-p[1], p[0]))
    return out
