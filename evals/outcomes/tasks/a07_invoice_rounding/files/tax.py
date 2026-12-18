from money import percent_of


def tax_amount(taxable_cents, rate):
    return percent_of(taxable_cents, rate)
