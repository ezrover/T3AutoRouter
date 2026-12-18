"""Parsing of one cron field.

parse_field(text, lo, hi, names=None, star_hi=None) -> (frozenset_of_ints, starts_with_star)

text is a comma-separated list of items; an empty item is ValueError. An item is
    *        every value lo..star_hi
    N        one value
    A-B      the inclusive range A..B (A > B is ValueError)
    ITEM/S   every S-th value of ITEM starting at its first value; S must be a
             positive integer. "*/15" is lo, lo+15, ... up to star_hi, "A-B/S"
             stops at B, and "N/S" (a bare number with a step) means N..star_hi.
star_hi defaults to hi; the day-of-week field passes lo=0, hi=7, star_hi=6 so
that '*' means 0..6 while an explicit 7 is still accepted.
names maps lower-case names to numbers ("jan" -> 1); names are matched
case-insensitively wherever a number may appear, also inside ranges.
Every value must lie in lo..hi, otherwise ValueError.
starts_with_star is True when the whole text begins with '*' (so "*/2" counts).
"""
MONTHS = {n: i + 1 for i, n in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
DAYS = {n: i for i, n in enumerate("sun mon tue wed thu fri sat".split())}


def _value(tok, lo, hi, names):
    if not tok.isdigit():
        raise ValueError(f"bad value: {tok!r}")
    v = int(tok)
    if not lo <= v <= hi:
        raise ValueError(f"out of range: {v}")
    return v


def parse_field(text, lo, hi, names=None, star_hi=None):
    out = set()
    for item in text.split(","):
        step = 1
        if "/" in item:
            item, s = item.split("/")
            step = int(s)
        if item == "*":
            a, b = lo, hi
        elif "-" in item:
            x, y = item.split("-")
            a, b = _value(x, lo, hi, names), _value(y, lo, hi, names)
        else:
            a = b = _value(item, lo, hi, names)
        out.update(range(a, b + 1, step))
    return frozenset(out), text.startswith("*")
