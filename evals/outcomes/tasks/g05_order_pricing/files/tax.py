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


def tax_on_net(net_cents, bp):
    raise NotImplementedError


def split_gross(gross_cents, bp):
    raise NotImplementedError
