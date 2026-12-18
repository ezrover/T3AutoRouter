from fractions import Fraction
from math import floor

from money import parse_cents


def invoice_total(items, tax_rate):
    rate = Fraction(tax_rate.strip()) / 100
    lines = []
    subtotal = 0
    tax = 0
    for price, qty in items:
        net = parse_cents(price) * qty
        t = floor(net * rate + Fraction(1, 2))
        lines.append(net + t)
        subtotal += net
        tax += t
    return {"lines": lines, "subtotal": subtotal, "tax": tax, "total": subtotal + tax}


def split_cents(total, weights):
    if not weights or any(w <= 0 for w in weights):
        raise ValueError("weights must be positive")
    W = sum(weights)
    base = [total * w // W for w in weights]
    rem = [total * w % W for w in weights]
    left = total - sum(base)
    order = sorted(range(len(weights)), key=lambda i: (-rem[i], i))
    for i in order[:left]:
        base[i] += 1
    return base
