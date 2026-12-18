import pytest
from roman import to_roman, from_roman

def test_known():
    for n, s in [(1, "I"), (4, "IV"), (9, "IX"), (14, "XIV"), (40, "XL"), (90, "XC"),
                 (400, "CD"), (1994, "MCMXCIV"), (2024, "MMXXIV"), (3999, "MMMCMXCIX"), (3888, "MMMDCCCLXXXVIII")]:
        assert to_roman(n) == s
        assert from_roman(s) == n

def test_roundtrip_all():
    for n in range(1, 4000):
        assert from_roman(to_roman(n)) == n

@pytest.mark.parametrize("n", [0, -5, 4000, 10**6])
def test_to_bad(n):
    with pytest.raises(ValueError):
        to_roman(n)

@pytest.mark.parametrize("s", ["", "IIII", "IC", "VX", "iv", "IIX", "XM", "MMMM", "VV", "IXI", "ABC", "CMC", "LC", "DM"])
def test_from_bad(s):
    with pytest.raises(ValueError):
        from_roman(s)
