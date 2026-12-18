"""Money text <-> integer cents.

parse_money(text) -> int (cents)
  * Surrounding whitespace is ignored.
  * Negative: a "-" before the "$" or after it ("-$5", "$-5", "-5"), or the whole
    amount wrapped in parentheses ("(12.00)"). More than one of these, or none
    mixed ("-$-5", "(-5)"), is invalid.
  * One optional "$".
  * Digits with optional thousands commas. If any comma is present the first group
    has 1 to 3 digits and every later group exactly 3 ("1,234,567" ok; "12,34" and
    "1,2345" are not).
  * Optional fraction: "." plus 1 or 2 digits ("1.5" is 150 cents). ".5" and "5."
    are invalid.
  * Anything else raises ValueError. Only ASCII digits count.

format_money(cents) -> str
  "$1,234.50"; negative amounts "-$1,234.50"; always two decimals.
"""
import re

_RE = re.compile(r"^(-)?(\$)?(-)?([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.([0-9]{1,2}))?$")


def parse_money(text):
    s = text.strip()
    paren = len(s) >= 2 and s[0] == "(" and s[-1] == ")"
    if paren:
        s = s[1:-1]
    m = _RE.match(s)
    if not m:
        raise ValueError(f"bad money: {text!r}")
    signs = (1 if m.group(1) else 0) + (1 if m.group(3) else 0) + (1 if paren else 0)
    if signs > 1:
        raise ValueError(f"bad money: {text!r}")
    cents = int(m.group(4).replace(",", "")) * 100 + int((m.group(5) or "0").ljust(2, "0"))
    return -cents if signs else cents


def format_money(cents):
    sign = "-" if cents < 0 else ""
    whole, frac = divmod(abs(cents), 100)
    return f"{sign}${whole:,}.{frac:02d}"
