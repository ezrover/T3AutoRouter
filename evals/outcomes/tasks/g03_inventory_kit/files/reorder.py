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


def reorder_qty(on_hand, daily_sales, lead_days, safety_days, pack=1):
    raise NotImplementedError


def days_of_cover(on_hand, daily_sales):
    raise NotImplementedError


def plan(items):
    raise NotImplementedError
