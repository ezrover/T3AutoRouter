from datetime import datetime, timedelta, timezone
import pytest
from recur import expand

NY = "America/New_York"

def L(*a):
    return datetime(*a)

def U(*a):
    return datetime(*a, tzinfo=timezone.utc)

def check_utc(res):
    for r in res:
        assert r.tzinfo is not None and r.utcoffset() == timedelta(0)

def test_daily_keeps_wall_clock_across_spring_forward():
    r = expand(L(2024, 3, 8, 9, 30), NY, "daily", count=4)
    assert r == [U(2024, 3, 8, 14, 30), U(2024, 3, 9, 14, 30), U(2024, 3, 10, 13, 30), U(2024, 3, 11, 13, 30)]
    check_utc(r)

def test_daily_keeps_wall_clock_across_fall_back():
    r = expand(L(2024, 11, 2, 9, 0), NY, "daily", count=3)
    assert r == [U(2024, 11, 2, 13, 0), U(2024, 11, 3, 14, 0), U(2024, 11, 4, 14, 0)]

def test_nonexistent_time_shifts_forward():
    r = expand(L(2024, 3, 9, 2, 30), NY, "daily", count=3)
    assert r == [U(2024, 3, 9, 7, 30), U(2024, 3, 10, 7, 30), U(2024, 3, 11, 6, 30)]

def test_ambiguous_time_uses_first_occurrence():
    r = expand(L(2024, 11, 2, 1, 30), NY, "daily", count=3)
    assert r == [U(2024, 11, 2, 5, 30), U(2024, 11, 3, 5, 30), U(2024, 11, 4, 6, 30)]

def test_daily_interval_and_until_inclusive():
    r = expand(L(2024, 5, 1, 8, 0), "UTC", "daily", interval=3, until=L(2024, 5, 10, 8, 0))
    assert r == [U(2024, 5, 1, 8), U(2024, 5, 4, 8), U(2024, 5, 7, 8), U(2024, 5, 10, 8)]
    r = expand(L(2024, 5, 1, 8, 0), "UTC", "daily", interval=3, until=L(2024, 5, 10, 7, 59))
    assert r[-1] == U(2024, 5, 7, 8)

def test_until_before_start_is_empty():
    assert expand(L(2024, 5, 1, 8), "UTC", "daily", until=L(2024, 4, 1)) == []

def test_weekly_byweekday_start_midweek():
    r = expand(L(2024, 3, 6, 10, 0), "UTC", "weekly", count=5, byweekday=[2, 0])
    assert r == [U(2024, 3, 6, 10), U(2024, 3, 11, 10), U(2024, 3, 13, 10), U(2024, 3, 18, 10), U(2024, 3, 20, 10)]

def test_weekly_interval_two_uses_monday_weeks():
    r = expand(L(2024, 3, 6, 10, 0), "UTC", "weekly", interval=2, count=4, byweekday=[0, 2])
    assert r == [U(2024, 3, 6, 10), U(2024, 3, 18, 10), U(2024, 3, 20, 10), U(2024, 4, 1, 10)]

def test_weekly_sunday_start_week_boundary():
    r = expand(L(2024, 3, 10, 9, 0), "UTC", "weekly", count=3, byweekday=[6, 0])
    assert r == [U(2024, 3, 10, 9), U(2024, 3, 11, 9), U(2024, 3, 17, 9)]

def test_weekly_start_not_matching_is_excluded():
    # start is Sunday 2024-03-10, rule wants Mondays every 2 weeks, week of start is week 0
    r = expand(L(2024, 3, 10, 9, 0), "UTC", "weekly", interval=2, count=2, byweekday=[0])
    assert r == [U(2024, 3, 18, 9), U(2024, 4, 1, 9)]

def test_weekly_default_weekday_tokyo():
    r = expand(L(2024, 3, 4, 7, 0), "Asia/Tokyo", "weekly", until=L(2024, 3, 18, 7, 0))
    assert r == [U(2024, 3, 3, 22), U(2024, 3, 10, 22), U(2024, 3, 17, 22)]
    r = expand(L(2024, 3, 4, 7, 0), "Asia/Tokyo", "weekly", until=L(2024, 3, 18, 6, 59))
    assert len(r) == 2

def test_weekly_across_dst():
    r = expand(L(2024, 3, 6, 9, 0), NY, "weekly", count=3)
    assert r == [U(2024, 3, 6, 14), U(2024, 3, 13, 13), U(2024, 3, 20, 13)]

def test_monthly_skips_missing_days():
    r = expand(L(2024, 1, 31, 9, 0), "UTC", "monthly", count=5)
    assert r == [U(2024, 1, 31, 9), U(2024, 3, 31, 9), U(2024, 5, 31, 9), U(2024, 7, 31, 9), U(2024, 8, 31, 9)]

def test_monthly_interval_with_dst():
    r = expand(L(2024, 1, 15, 11, 0), NY, "monthly", interval=2, count=3)
    assert r == [U(2024, 1, 15, 16), U(2024, 3, 15, 15), U(2024, 5, 15, 15)]

def test_monthly_leap_day_until():
    r = expand(L(2024, 2, 29, 12, 0), "UTC", "monthly", interval=12, until=L(2029, 1, 1))
    assert r == [U(2024, 2, 29, 12), U(2028, 2, 29, 12)]

def test_monthly_year_rollover():
    r = expand(L(2024, 11, 5, 8, 0), "UTC", "monthly", count=4)
    assert r == [U(2024, 11, 5, 8), U(2024, 12, 5, 8), U(2025, 1, 5, 8), U(2025, 2, 5, 8)]

def test_exdates_removed_but_count_unaffected():
    r = expand(L(2024, 5, 1, 8, 0), "UTC", "daily", count=5, exdates=[L(2024, 5, 3, 8, 0), L(2030, 1, 1)])
    assert r == [U(2024, 5, 1, 8), U(2024, 5, 2, 8), U(2024, 5, 4, 8), U(2024, 5, 5, 8)]

def test_exdate_matches_local_time_in_dst_zone():
    r = expand(L(2024, 3, 9, 9, 30), NY, "daily", count=3, exdates=[L(2024, 3, 10, 9, 30)])
    assert r == [U(2024, 3, 9, 14, 30), U(2024, 3, 11, 13, 30)]

def test_count_zero():
    assert expand(L(2024, 5, 1, 8), "UTC", "daily", count=0) == []

@pytest.mark.parametrize("kw", [
    dict(), dict(count=2, until=L(2025, 1, 1)), dict(count=2, freq="yearly"), dict(count=2, interval=0),
])
def test_value_errors(kw):
    freq = kw.pop("freq", "daily")
    with pytest.raises(ValueError):
        expand(L(2024, 5, 1, 8), "UTC", freq, **kw)

def test_sorted_output():
    r = expand(L(2024, 3, 6, 10, 0), "UTC", "weekly", count=6, byweekday=[4, 0, 2])
    assert r == sorted(r)
