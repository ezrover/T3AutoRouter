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


def make_sku(prefix, number):
    raise NotImplementedError


def valid_sku(s):
    raise NotImplementedError


def parse_sku(s):
    raise NotImplementedError
