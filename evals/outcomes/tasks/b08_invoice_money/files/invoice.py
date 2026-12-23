from money import parse_cents


def invoice_total(items, tax_rate):
    rate = float(tax_rate) / 100
    lines = []
    subtotal = 0
    tax = 0
    for price, qty in items:
        net = parse_cents(price) * qty
        t = round(net * rate)
        lines.append(net + t)
        subtotal += net
        tax += t
    return {"lines": lines, "subtotal": subtotal, "tax": tax, "total": subtotal + tax}


def split_cents(total, weights):
    shares = [round(total * w / sum(weights)) for w in weights]
    shares[-1] += total - sum(shares)
    return shares
