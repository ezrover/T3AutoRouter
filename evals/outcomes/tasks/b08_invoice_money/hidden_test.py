import pytest
from money import parse_cents, format_cents
from invoice import invoice_total, split_cents

@pytest.mark.parametrize("s,c", [("19.99", 1999), ("20", 2000), ("0.5", 50), ("0.29", 29), ("1.15", 115),
                                 ("-0.05", -5), ("0", 0), ("4.35", 435), ("0.07", 7), ("-12.30", -1230), ("1000000.01", 100000001)])
def test_parse(s, c):
    assert parse_cents(s) == c

@pytest.mark.parametrize("s", ["1.234", "abc", "", "1.", "--1", "1,5", "1e2"])
def test_parse_bad(s):
    with pytest.raises(ValueError):
        parse_cents(s)

def test_format():
    assert format_cents(1999) == "19.99"
    assert format_cents(-5) == "-0.05"
    assert format_cents(0) == "0.00"
    assert format_cents(-250) == "-2.50"
    assert format_cents(7) == "0.07"

def test_roundtrip():
    for c in (-1999, -100, -1, 0, 1, 99, 100, 123456):
        assert parse_cents(format_cents(c)) == c

def test_tax_half_up():
    r = invoice_total([("0.05", 1)], "10")     # 0.5 cent -> 1
    assert r == {"lines": [6], "subtotal": 5, "tax": 1, "total": 6}
    r = invoice_total([("0.25", 1)], "10")     # 2.5 -> 3
    assert r["tax"] == 3
    r = invoice_total([("0.15", 1)], "10")     # 1.5 -> 2
    assert r["tax"] == 2

def test_tax_per_line_rounding():
    r = invoice_total([("0.10", 1), ("0.10", 1), ("0.10", 1)], "8.25")   # each 0.825c -> 1
    assert r["lines"] == [11, 11, 11] and r["tax"] == 3 and r["total"] == 33

def test_float_trap():
    r = invoice_total([("0.29", 3)], "0")
    assert r["subtotal"] == 87 and r["total"] == 87
    r = invoice_total([("19.99", 3), ("5.00", 2)], "8.25")
    # 5997 * .0825 = 494.7525 -> 495 ; 1000 * .0825 = 82.5 -> 83
    assert r["lines"] == [5997 + 495, 1000 + 83]
    assert r["subtotal"] == 6997 and r["tax"] == 578 and r["total"] == 7575

def test_empty_invoice():
    assert invoice_total([], "5") == {"lines": [], "subtotal": 0, "tax": 0, "total": 0}

def test_split_exact():
    assert split_cents(100, [1, 1, 1]) == [34, 33, 33]
    assert split_cents(10, [1, 1, 1, 1]) == [3, 3, 2, 2]
    assert split_cents(0, [1, 2]) == [0, 0]

def test_split_largest_remainder():
    # 100 * [1,2,3,4]/10 exact
    assert split_cents(100, [1, 2, 3, 4]) == [10, 20, 30, 40]
    # shares 3.333.., 6.666..: remainder goes to the larger fraction
    assert split_cents(10, [1, 2]) == [3, 7]
    # 7 cents over [5,3,2]: 3.5 2.1 1.4 -> floors 3,2,1 left 1 -> index0 (.5)
    assert split_cents(7, [5, 3, 2]) == [4, 2, 1]
    # tie on remainder -> earliest
    assert split_cents(1, [1, 1]) == [1, 0]

def test_split_sum_property():
    import random
    r = random.Random(5)
    for _ in range(200):
        n = r.randint(1, 6)
        w = [r.randint(1, 50) for _ in range(n)]
        t = r.randint(0, 100000)
        s = split_cents(t, w)
        assert sum(s) == t and all(x >= 0 for x in s)
        for x, wi in zip(s, w):
            assert abs(x - t * wi / sum(w)) < 1
