from decimal import Decimal

import pytest

from allocate import allocate
from currency import exponent
from invoice import Invoice
from money import from_minor, fmt, to_minor


def test_unknown_currency():
    with pytest.raises(ValueError, match="unknown currency: XYZ"):
        exponent("XYZ")
    with pytest.raises(ValueError):
        to_minor("1", "XYZ")


@pytest.mark.parametrize("amt,cur,want", [
    ("2.675", "USD", 268), ("-2.675", "USD", -268), ("1.005", "USD", 101),
    ("0.5", "JPY", 1), ("-0.5", "JPY", -1), ("2.5", "JPY", 3),
    (Decimal("0.125"), "KWD", 125), ("0.1255", "KWD", 126),
    ("1,234.5", "USD", 123450), (" 7 ", "USD", 700), (7, "JPY", 7),
    ("0.004", "USD", 0), ("-0.004", "USD", 0),
])
def test_to_minor(amt, cur, want):
    assert to_minor(amt, cur) == want


@pytest.mark.parametrize("bad", ["1,23.4", "abc", "", "1.2.3", "12,34", "--1"])
def test_to_minor_invalid_text(bad):
    with pytest.raises(ValueError):
        to_minor(bad, "USD")


@pytest.mark.parametrize("bad", [1.5, True])
def test_to_minor_types(bad):
    with pytest.raises(TypeError):
        to_minor(bad, "USD")


def test_from_minor_and_fmt():
    assert from_minor(1234, "USD") == Decimal("12.34")
    assert from_minor(5, "KWD") == Decimal("0.005")
    assert fmt(-123456, "USD") == "-1,234.56"
    assert fmt(5, "JPY") == "5"
    assert fmt(1234567, "JPY") == "1,234,567"
    assert fmt(-5, "KWD") == "-0.005"
    assert fmt(0, "USD") == "0.00"
    assert fmt(7, "USD") == "0.07"


def test_allocate_basic():
    assert allocate(100, [1, 1, 1]) == [34, 33, 33]
    assert allocate(100, [1, 2]) == [33, 67]
    assert allocate(1, [1, 1]) == [1, 0]
    assert allocate(5, [0, 1, 1]) == [0, 3, 2]
    assert allocate(0, [3, 4]) == [0, 0]
    assert allocate(-100, [1, 1, 1]) == [-34, -33, -33]
    assert allocate(-1, [1, 1]) == [-1, 0]


def test_allocate_big_exact():
    w = [3, 7, 11, 13]
    t = 10 ** 18 + 7
    parts = allocate(t, w)
    assert sum(parts) == t
    assert all(abs(p - t * x / sum(w)) < 1 for p, x in zip(parts, w))


@pytest.mark.parametrize("w", [[], [0, 0], [-1, 2], [1.5, 1], [True, 1]])
def test_allocate_bad_weights(w):
    with pytest.raises(ValueError):
        allocate(10, w)


def test_invoice_tax_rounded_per_line_half_away():
    inv = Invoice("USD")
    inv.add_line("A", "19.99", 3, "7.5")      # net 5997, tax 449.775 -> 450
    inv.add_line("B", "0.10", 5, "10")        # net 50, tax 5.0
    assert inv.totals() == {"subtotal": 6047, "discount": 0, "tax": 455, "total": 6502}
    three = Invoice("USD")
    for _ in range(3):
        three.add_line("x", "1.05", 1, "5")   # 5.25 -> 5 each
    assert three.totals()["tax"] == 15


def test_invoice_discount_spread_and_tax_on_discounted():
    inv = Invoice("USD")
    inv.add_line("A", "19.99", 3, "7.5")
    inv.add_line("B", "0.10", 5, "10")
    inv.set_discount("10")
    assert inv.lines() == [
        {"desc": "A", "net": 5997, "discount": 600, "tax": 405},
        {"desc": "B", "net": 50, "discount": 5, "tax": 5},
    ]
    assert inv.totals() == {"subtotal": 6047, "discount": 605, "tax": 410, "total": 5852}


def test_invoice_discount_remainder_goes_to_lowest_index():
    inv = Invoice("USD")
    for _ in range(3):
        inv.add_line("x", "1.05", 1, "5")
    inv.set_discount("33.3")                  # 104.895 -> 105, 35 each
    assert [l["discount"] for l in inv.lines()] == [35, 35, 35]
    inv.set_discount("1")                     # 3.15 -> 3: one unit each... [1,1,1]
    assert [l["discount"] for l in inv.lines()] == [1, 1, 1]
    inv.set_discount("0.5")                   # 1.575 -> 2: lowest indices first
    assert [l["discount"] for l in inv.lines()] == [1, 1, 0]


def test_invoice_zero_nets_with_discount():
    inv = Invoice("USD")
    inv.add_line("free", "0", 2)
    inv.set_discount("50")
    assert inv.totals() == {"subtotal": 0, "discount": 0, "tax": 0, "total": 0}
    assert Invoice("USD").totals() == {"subtotal": 0, "discount": 0, "tax": 0, "total": 0}


def test_invoice_unit_price_rounded_before_multiplying():
    inv = Invoice("USD")
    inv.add_line("bulk", "0.005", 100)        # unit -> 1 cent, net 100 (not 50)
    assert inv.lines()[0]["net"] == 100


def test_invoice_yen():
    inv = Invoice("JPY")
    inv.add_line("a", "100.5", 2, "10")       # unit 101, net 202, tax 20.2 -> 20
    assert inv.totals() == {"subtotal": 202, "discount": 0, "tax": 20, "total": 222}


def test_invoice_validation():
    inv = Invoice("USD")
    for bad_qty in (0, -1, 1.0, True):
        with pytest.raises(ValueError):
            inv.add_line("x", "1", bad_qty)
    for bad_rate in ("-1", "100.1"):
        with pytest.raises(ValueError):
            inv.add_line("x", "1", 1, bad_rate)
    for bad_pct in ("-0.1", "100.5"):
        with pytest.raises(ValueError):
            inv.set_discount(bad_pct)
    inv.set_discount("100")
    inv.set_discount(0)
