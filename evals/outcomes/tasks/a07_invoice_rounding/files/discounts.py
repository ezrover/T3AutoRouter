from money import percent_of


def discount_amount(subtotal_cents, pct):
    return percent_of(subtotal_cents, pct)
