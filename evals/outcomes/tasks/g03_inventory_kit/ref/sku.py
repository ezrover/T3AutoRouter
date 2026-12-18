"""SKU codes: PREFIX-NNNNNN-C

  * PREFIX: 2 to 4 ASCII uppercase letters.
  * NNNNNN: the item number, 0..999999, zero padded to 6 digits.
  * C: Luhn check digit of the six digits. To compute it: walk the six digits from
    the right, double every digit at an even step counting from 1 (the rightmost
    digit is doubled), subtract 9 from any doubled value above 9, add everything up;
    C = (10 - total % 10) % 10.  Examples: 000001 -> 8, 123456 -> 6, 000000 -> 0.

make_sku(prefix, number) -> str. ValueError for a bad prefix, or a number that is
  not an int in range (bool is not accepted).
valid_sku(s) -> bool. True only for a str of exactly the shape above (ASCII only,
  no surrounding whitespace) with the right check digit. Never raises.
parse_sku(s) -> (prefix, number as int). ValueError if valid_sku(s) is false.
"""


import re

_SHAPE = re.compile(r"([A-Z]{2,4})-([0-9]{6})-([0-9])")


def _check(digits):
    total = 0
    for step, ch in enumerate(reversed(digits), start=1):
        d = int(ch)
        if step % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - total % 10) % 10


def make_sku(prefix, number):
    if not isinstance(prefix, str) or not re.fullmatch(r"[A-Z]{2,4}", prefix):
        raise ValueError("bad prefix")
    if type(number) is not int or not 0 <= number <= 999999:
        raise ValueError("bad number")
    digits = f"{number:06d}"
    return f"{prefix}-{digits}-{_check(digits)}"


def valid_sku(s):
    if not isinstance(s, str):
        return False
    m = _SHAPE.fullmatch(s)
    return bool(m) and int(m.group(3)) == _check(m.group(2))


def parse_sku(s):
    if not valid_sku(s):
        raise ValueError(f"invalid sku: {s!r}")
    m = _SHAPE.fullmatch(s)
    return m.group(1), int(m.group(2))
