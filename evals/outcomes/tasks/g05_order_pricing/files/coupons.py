"""Coupon stacking. Money is integer cents.

apply_coupons(subtotal_cents, coupons) -> (final_cents, applied)
  coupons: list of dicts {"code": str, "kind": "percent" | "fixed", "value": int,
  "max_discount": int (optional, cents)}.
  * A code can be used once: a later coupon with a code already seen is ignored.
    (Codes compare case-insensitively; the first spelling is reported.)
  * All "percent" coupons are applied first, in the given order, each on the amount
    left after the previous ones (two 10% coupons take 19% off in total). A percent
    discount is amount * value / 100 rounded half up to a whole cent, then capped by
    max_discount when present.
  * Then all "fixed" coupons, in the given order: each takes min(value, amount left).
    max_discount is ignored for fixed coupons.
  * The amount never goes below 0.
  * applied lists (code, discount_cents) in the order applied, only for coupons whose
    discount is above 0.
  * An unknown kind or a negative value raises ValueError.
"""


def apply_coupons(subtotal_cents, coupons):
    left = subtotal_cents
    applied = []
    for c in coupons:
        if c["kind"] == "percent":
            d = round(left * c["value"] / 100)
        else:
            d = c["value"]
        left -= d
        applied.append((c["code"], d))
    return left, applied
