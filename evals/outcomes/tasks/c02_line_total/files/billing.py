def line_total(unit_price, qty, tax_rate_percent):
    """Total for a line including tax."""
    net = float(unit_price) * qty
    gross = net * (1 + float(tax_rate_percent) / 100)
    return round(gross, 2)
