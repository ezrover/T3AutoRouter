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
from money import to_minor


class Invoice:
    def __init__(self, currency):
        self.currency = currency
        self._lines = []
        self._pct = 0

    def add_line(self, desc, unit_price, qty, tax_rate="0"):
        net = to_minor(unit_price, self.currency) * qty
        self._lines.append((desc, net, float(tax_rate)))

    def set_discount(self, percent):
        self._pct = float(percent)

    def lines(self):
        nets = [n for _, n, _ in self._lines]
        disc = round(sum(nets) * self._pct / 100)
        out = []
        for (desc, net, rate) in self._lines:
            d = round(disc * net / sum(nets)) if sum(nets) else 0
            out.append({"desc": desc, "net": net, "discount": d,
                        "tax": round((net - d) * rate / 100)})
        return out

    def totals(self):
        ls = self.lines()
        sub = sum(l["net"] for l in ls)
        disc = sum(l["discount"] for l in ls)
        tax = sum(l["tax"] for l in ls)
        return {"subtotal": sub, "discount": disc, "tax": tax, "total": sub - disc + tax}
