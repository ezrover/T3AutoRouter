from decimal import Decimal
import pytest
from billing import line_total

@pytest.mark.parametrize("price,qty,rate,expected", [
    ("1.005", 1, "0", "1.01"),
    ("2.675", 1, "0", "2.68"),
    ("0.10", 3, "0", "0.30"),
    ("19.99", 3, "8.25", "64.92"),
    ("10.00", 1, "7.5", "10.75"),
    ("0.01", 1, "50", "0.02"),   # 0.015 -> 0.02
    ("100", 0, "20", "0.00"),
    ("1.10", 7, "0", "7.70"),
])
def test_values(price, qty, rate, expected):
    r = line_total(price, qty, rate)
    assert isinstance(r, Decimal)
    assert r == Decimal(expected)
    assert str(r) == expected
