"""Tax in integer cents. Rates are basis points (825 = 8.25%). Integer arithmetic only.

Rounding is "half away from zero": 86.5 -> 87, -86.5 -> -87, 86.4 -> 86.

tax_on_net(net_cents, bp) -> int
  The tax added on top of a net amount: net * bp / 10000, rounded.
split_gross(gross_cents, bp) -> (net, tax)
  Split a tax-inclusive amount. net = gross * 10000 / (10000 + bp), rounded; tax is
  gross - net, so net + tax == gross always.
Both: bp < 0 or non-int arguments (bool included) raise ValueError. Negative
amounts (refunds) are allowed.
"""


def _check(amount, bp):
    if type(amount) is not int or type(bp) is not int or bp < 0:
        raise ValueError("amount and bp must be ints, bp >= 0")


def _div_round(n, d):
    q, r = divmod(abs(n), d)
    if 2 * r >= d:
        q += 1
    return q if n >= 0 else -q


def tax_on_net(net_cents, bp):
    _check(net_cents, bp)
    return _div_round(net_cents * bp, 10000)


def split_gross(gross_cents, bp):
    _check(gross_cents, bp)
    net = _div_round(gross_cents * 10000, 10000 + bp)
    return net, gross_cents - net
