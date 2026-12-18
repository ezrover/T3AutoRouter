from invoice import Invoice
from money import to_minor, fmt
from allocate import allocate


def test_basic():
    assert to_minor("12.34", "USD") == 1234
    assert to_minor(5, "JPY") == 5
    assert allocate(90, [1, 1, 1]) == [30, 30, 30]


def test_invoice_simple():
    inv = Invoice("USD")
    inv.add_line("pen", "2.00", 3, "10")
    assert inv.totals() == {"subtotal": 600, "discount": 0, "tax": 60, "total": 660}
