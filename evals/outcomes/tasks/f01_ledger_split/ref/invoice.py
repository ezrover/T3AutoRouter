"""Invoice totals, all in integer minor units of one currency.

add_line(desc, unit_price, qty, tax_rate="0")
    unit_price is converted with to_minor FIRST; net = unit_minor * qty.
    qty is an int >= 1 (ValueError otherwise, bool excluded). tax_rate is a
    percentage string/Decimal such as "7.5"; it must be between 0 and 100.
set_discount(percent)
    Percentage 0..100 (ValueError otherwise) taken off the invoice subtotal.
    discount = subtotal * percent / 100 rounded half away from zero to a minor
    unit, then spread over the lines with allocate(discount, line_nets) so the
    line discounts sum exactly to the invoice discount. When every net is 0 the
    discount is 0 and each line discount is 0 (no error).
Per line: taxable = net - line_discount; tax = taxable * rate / 100 rounded half
    away from zero, rounded ONCE PER LINE (the invoice tax is the sum of the
    rounded line taxes).
totals() -> {"subtotal", "discount", "tax", "total"} with
    total = subtotal - discount + tax.
lines() -> list of {"desc", "net", "discount", "tax"} in insertion order.
"""
from decimal import Decimal

from allocate import allocate
from money import round_half_away, to_minor


class Invoice:
    def __init__(self, currency):
        self.currency = currency
        self._lines = []
        self._pct = Decimal(0)

    def add_line(self, desc, unit_price, qty, tax_rate="0"):
        if type(qty) is not int or qty < 1:
            raise ValueError("qty must be an int >= 1")
        rate = Decimal(str(tax_rate))
        if not (0 <= rate <= 100):
            raise ValueError("tax_rate out of range")
        net = to_minor(unit_price, self.currency) * qty
        self._lines.append((desc, net, rate))

    def set_discount(self, percent):
        p = Decimal(str(percent))
        if not (0 <= p <= 100):
            raise ValueError("discount out of range")
        self._pct = p

    def lines(self):
        nets = [n for _, n, _ in self._lines]
        sub = sum(nets)
        disc = round_half_away(Decimal(sub) * self._pct / 100)
        if sub == 0 or not nets:
            parts = [0] * len(nets)
        else:
            parts = allocate(disc, nets)
        out = []
        for (desc, net, rate), d in zip(self._lines, parts):
            out.append({"desc": desc, "net": net, "discount": d,
                        "tax": round_half_away(Decimal(net - d) * rate / 100)})
        return out

    def totals(self):
        ls = self.lines()
        sub = sum(l["net"] for l in ls)
        disc = sum(l["discount"] for l in ls)
        tax = sum(l["tax"] for l in ls)
        return {"subtotal": sub, "discount": disc, "tax": tax, "total": sub - disc + tax}
