"""Shipping cost in cents.

BANDS: (max_grams, base_cents) in ascending order.
ZONES: zone name -> percent of the base price.

shipping_cost(weight_g, zone, order_cents=0) -> int
  * weight_g is an int of grams, 1..30000, else ValueError.
  * The band is the first one with weight_g <= max_grams.
  * An unknown zone raises ValueError.
  * Price = base * percent / 100, rounded UP to the next multiple of 5 cents
    (exact integer math; 607.5 -> 610, 610 stays 610).
  * Free shipping: zone "local" with order_cents >= 5000 costs 0 (still validates
    weight and zone first).
"""

BANDS = [(500, 450), (2000, 800), (10000, 1500), (30000, 3500)]
ZONES = {"local": 100, "national": 120, "remote": 135, "intl": 250}


def shipping_cost(weight_g, zone, order_cents=0):
    if type(weight_g) is not int or not 1 <= weight_g <= 30000:
        raise ValueError("weight_g must be an int in 1..30000")
    if zone not in ZONES:
        raise ValueError(f"unknown zone {zone!r}")
    base = next(cents for max_g, cents in BANDS if weight_g <= max_g)
    if zone == "local" and order_cents >= 5000:
        return 0
    return -(-base * ZONES[zone] // 500) * 5
