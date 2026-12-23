from datetime import datetime, timezone
import pytest
from business import is_open, next_open

def u(*a):
    return datetime(*a, tzinfo=timezone.utc)

NY = "America/New_York"

def test_is_open_ny_winter_boundaries():
    assert is_open(u(2024, 3, 8, 14, 0), NY)       # 09:00 EST
    assert not is_open(u(2024, 3, 8, 13, 59), NY)
    assert is_open(u(2024, 3, 8, 21, 59), NY)      # 16:59 EST
    assert not is_open(u(2024, 3, 8, 22, 0), NY)

def test_is_open_ny_summer_boundaries():
    assert is_open(u(2024, 3, 11, 13, 0), NY)      # 09:00 EDT
    assert not is_open(u(2024, 3, 11, 12, 59), NY)
    assert is_open(u(2024, 3, 11, 20, 59), NY)
    assert not is_open(u(2024, 3, 11, 21, 0), NY)

def test_weekday_uses_local_date():
    # Friday 15:30 UTC is Saturday 00:30 in Tokyo
    assert not is_open(u(2024, 3, 8, 15, 30), "Asia/Tokyo")
    # Sunday 23:30 UTC is Monday 08:30 in Tokyo
    assert not is_open(u(2024, 3, 10, 23, 30), "Asia/Tokyo")
    assert is_open(u(2024, 3, 11, 0, 0), "Asia/Tokyo")   # Monday 09:00 JST

def test_new_york_sunday_evening_closed():
    assert not is_open(u(2024, 3, 11, 2, 0), NY)

def test_next_open_when_open_returns_same():
    t = u(2024, 3, 12, 15, 17)
    assert next_open(t, NY) == t

def test_next_open_before_opening_same_day():
    assert next_open(u(2024, 3, 11, 10, 0), NY) == u(2024, 3, 11, 13, 0)

def test_next_open_over_weekend_across_dst_start():
    # Fri 18:00 EST -> Mon 09:00 EDT (DST began Sunday)
    r = next_open(u(2024, 3, 8, 23, 0), NY)
    assert r == u(2024, 3, 11, 13, 0)
    assert r.utcoffset().total_seconds() == 0

def test_next_open_over_weekend_across_dst_end():
    # Fri 18:00 EDT -> Mon 09:00 EST (DST ended Sunday)
    assert next_open(u(2024, 11, 1, 22, 0), NY) == u(2024, 11, 4, 14, 0)

def test_next_open_after_close_midweek():
    assert next_open(u(2024, 3, 12, 21, 0), NY) == u(2024, 3, 13, 13, 0)

def test_next_open_tokyo_friday_evening():
    assert next_open(u(2024, 3, 8, 8, 0), "Asia/Tokyo") == u(2024, 3, 11, 0, 0)

def test_next_open_saturday_local_but_friday_utc():
    assert next_open(u(2024, 3, 8, 15, 30), "Asia/Tokyo") == u(2024, 3, 11, 0, 0)

def test_naive_rejected():
    with pytest.raises(ValueError):
        is_open(datetime(2024, 3, 8, 14, 0), NY)
    with pytest.raises(ValueError):
        next_open(datetime(2024, 3, 8, 14, 0), NY)
