"""Size units and parsing.

parse_size(text) -> int number of bytes.
Grammar: a non-negative decimal number (digits with an optional fractional
part, no sign, no exponent), then optionally ONE space or none, then optionally
a unit. No unit means bytes. Units are case-sensitive:
  decimal: B, kB (1000), MB (1000**2), GB (1000**3), TB (1000**4)
  binary:  KiB (1024), MiB (1024**2), GiB (1024**3), TiB (1024**4)
The value is computed exactly (no binary floating point) and rounded to the
nearest whole byte, with exact halves rounded up: "2.5B" is 3 bytes.
Anything else raises ValueError (including leading/trailing whitespace).
"""
import re
from decimal import ROUND_HALF_UP, Decimal

DECIMAL = [("B", 1), ("kB", 1000), ("MB", 1000**2), ("GB", 1000**3), ("TB", 1000**4)]
BINARY = [("B", 1), ("KiB", 1024), ("MiB", 1024**2), ("GiB", 1024**3), ("TiB", 1024**4)]
MULT = dict(DECIMAL + BINARY[1:])

_RE = re.compile(r"^(\d+(?:\.\d+)?) ?(B|kB|MB|GB|TB|KiB|MiB|GiB|TiB)?$")


def parse_size(text: str) -> int:
    m = _RE.match(text)
    if not m:
        raise ValueError(f"bad size {text!r}")
    number, unit = m.groups()
    return int((Decimal(number) * MULT.get(unit or "B", 1)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
