"""Duration text <-> seconds.

Units: w=604800, d=86400, h=3600, m=60, s=1 (lower case only).

parse_duration(text) -> int seconds
  text is one or more "<digits><unit>" tokens, e.g. "1h30m", "2d 3h", "90s". Tokens
  may be separated by a single space or by nothing ("1d 2h3m" is fine). Units must appear in strictly descending order
  (w, d, h, m, s) and at most once each. Digits are ASCII, any length. "0s" is valid.
  ValueError for: empty text, a number without unit, an unknown unit, a repeated or
  out-of-order unit, a sign, other characters, leading/trailing/double spaces.

format_duration(seconds) -> str
  The shortest exact form using w, d, h, m, s, largest units first, zero units
  skipped, no spaces: 93784 -> "1d2h3m4s", 604800 -> "1w". 0 -> "0s".
  Negative or non-int input raises ValueError (bool is not accepted).
"""


import re

_UNITS = (("w", 604800), ("d", 86400), ("h", 3600), ("m", 60), ("s", 1))
_RE = re.compile(r"[0-9]+[wdhms](?: ?[0-9]+[wdhms])*")


def parse_duration(text):
    if not isinstance(text, str) or not _RE.fullmatch(text):
        raise ValueError(f"bad duration: {text!r}")
    order = [u for u, _ in _UNITS]
    last = -1
    total = 0
    for num, unit in re.findall(r"([0-9]+)([wdhms])", text):
        idx = order.index(unit)
        if idx <= last:
            raise ValueError(f"unit out of order: {text!r}")
        last = idx
        total += int(num) * dict(_UNITS)[unit]
    return total


def format_duration(seconds):
    if type(seconds) is not int or seconds < 0:
        raise ValueError("seconds must be a non-negative int")
    if seconds == 0:
        return "0s"
    out = []
    for unit, size in _UNITS:
        n, seconds = divmod(seconds, size)
        if n:
            out.append(f"{n}{unit}")
    return "".join(out)
