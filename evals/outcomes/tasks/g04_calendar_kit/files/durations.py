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


def parse_duration(text):
    raise NotImplementedError


def format_duration(seconds):
    raise NotImplementedError
