import re

_UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
_PART = re.compile(r"(\d+)\s*([dhmsDHMS])")


def parse_duration(text):
    t = text.strip()
    if not t:
        raise ValueError("empty duration")
    if t.isascii() and t.isdigit():
        return int(t)
    pos = 0
    seen = set()
    total = 0
    while pos < len(t):
        m = _PART.match(t, pos)
        if not m:
            raise ValueError("bad duration: %r" % text)
        unit = m.group(2).lower()
        if unit in seen:
            raise ValueError("repeated unit")
        seen.add(unit)
        total += int(m.group(1)) * _UNITS[unit]
        pos = m.end()
        while pos < len(t) and t[pos].isspace():
            pos += 1
    return total
