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


def parse_money(text):
    raise NotImplementedError


def format_money(cents):
    raise NotImplementedError
