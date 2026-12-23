def to_cents(amount):
    """Convert a dollar amount to integer cents."""
    return int(round(float(amount) * 100))


def percent_of(cents, pct):
    """pct percent of an integer cent amount, as integer cents."""
    return int(round(cents * float(pct) / 100))
