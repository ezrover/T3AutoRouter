from decimal import Decimal, ROUND_HALF_UP


def line_total(unit_price, qty, tax_rate_percent):
    """Total for a line including tax."""
    net = Decimal(unit_price) * qty
    gross = net * (1 + Decimal(tax_rate_percent) / 100)
    return gross.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
