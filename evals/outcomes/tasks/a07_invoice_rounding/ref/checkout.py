from decimal import Decimal, ROUND_HALF_UP
from discounts import discount_amount
from tax import tax_amount


def line_total(price, qty):
    d = Decimal(str(price)) * Decimal(str(qty)) * 100
    return int(d.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def invoice(items, discount_pct=0, tax_rate=0):
    subtotal = sum(line_total(i["price"], i["qty"]) for i in items)
    discount = discount_amount(subtotal, discount_pct)
    taxable = subtotal - discount
    tax = tax_amount(taxable, tax_rate)
    return {"subtotal": subtotal, "discount": discount, "taxable": taxable,
            "tax": tax, "total": taxable + tax}
