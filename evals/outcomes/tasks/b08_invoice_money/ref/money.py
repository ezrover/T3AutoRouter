import re
from decimal import Decimal

_RE = re.compile(r"^\s*(-?)(\d+)(?:\.(\d{1,2}))?\s*$")


def parse_cents(text):
    m = _RE.match(text) if isinstance(text, str) else None
    if not m:
        raise ValueError("bad amount: %r" % (text,))
    sign, whole, frac = m.groups()
    cents = int(whole) * 100 + int((frac or "").ljust(2, "0") or 0)
    return -cents if sign else cents


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    a = abs(cents)
    return "%s%d.%02d" % (sign, a // 100, a % 100)
