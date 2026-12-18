import pytest
from durations import parse_duration

@pytest.mark.parametrize("text,expected", [
    ("1h30m15s", 5415),
    ("1d 2H", 93600),
    ("90", 90),
    ("0", 0),
    ("  45m ", 2700),
    ("10s 5m", 310),
    ("2D3h4M5S", 2 * 86400 + 3 * 3600 + 4 * 60 + 5),
    ("0s", 0),
    ("100m", 6000),
    ("1h 1m 1s", 3661),
])
def test_valid(text, expected):
    r = parse_duration(text)
    assert r == expected and isinstance(r, int)

@pytest.mark.parametrize("text", [
    "", "   ", "5x", "1h1h", "-5s", "1.5h", "5 10s", "h", "1h garbage", "1h,2m", "s5", "1 h 2", "+5s", "1h-2m",
])
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_duration(text)
