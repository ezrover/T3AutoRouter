from decimal import Decimal, ROUND_HALF_UP


def _round_half_up(d):
    return int(d.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def to_cents(amount):
    """Convert a dollar amount to integer cents."""
    return _round_half_up(Decimal(str(amount)) * 100)


def percent_of(cents, pct):
    """pct percent of an integer cent amount, as integer cents."""
    return _round_half_up(Decimal(cents) * Decimal(str(pct)) / 100)
