"""Parse UTC offset strings into minutes east of UTC.

Accepted forms: "Z", "+HH", "-HH", "+HH:MM", "-HH:MM" (HH 00-14, MM 00-59).
The sign applies to the whole offset: "-03:30" is -210 minutes.
The result must lie within -12:00 .. +14:00 inclusive, otherwise ValueError.
Anything else (missing sign, "+0530", whitespace, ...) raises ValueError.
"""
import re

_RE = re.compile(r"^([+-])(\d{2})(?::(\d{2}))?$")


def parse_offset(text: str) -> int:
    if text == "Z":
        return 0
    m = _RE.match(text)
    if not m:
        raise ValueError(f"bad offset {text!r}")
    sign = -1 if m.group(1) == "-" else 1
    hours = int(m.group(2))
    minutes = int(m.group(3) or 0)
    if minutes > 59:
        raise ValueError("bad minutes")
    total = sign * (hours * 60 + minutes)
    if not -12 * 60 <= total <= 14 * 60:
        raise ValueError("offset out of range")
    return total
