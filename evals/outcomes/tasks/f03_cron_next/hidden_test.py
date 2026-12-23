import datetime as dt

import pytest

from calendar_util import cron_weekday, days_in_month, is_leap
from fields import parse_field
from schedule import Schedule

D = dt.datetime


@pytest.mark.parametrize("y,want", [(1900, False), (2000, True), (2100, False), (2024, True), (2023, False), (2400, True)])
def test_leap(y, want):
    assert is_leap(y) is want


def test_days_in_month():
    assert days_in_month(2100, 2) == 28 and days_in_month(2096, 2) == 29 and days_in_month(2023, 12) == 31
    with pytest.raises(ValueError):
        days_in_month(2024, 13)


def test_cron_weekday():
    assert cron_weekday(dt.date(2024, 3, 3)) == 0      # Sunday
    assert cron_weekday(dt.date(2024, 3, 4)) == 1
    assert cron_weekday(dt.date(2024, 3, 9)) == 6


def test_parse_field():
    assert parse_field("*/20", 0, 59) == (frozenset({0, 20, 40}), True)
    assert parse_field("10-50/20", 0, 59) == (frozenset({10, 30, 50}), False)
    assert parse_field("5/20", 0, 59)[0] == frozenset({5, 25, 45})
    assert parse_field("1,3-4,10", 0, 59)[0] == frozenset({1, 3, 4, 10})
    assert parse_field("mon-wed,sun", 0, 7, {"sun": 0, "mon": 1, "tue": 2, "wed": 3}, star_hi=6)[0] == frozenset({0, 1, 2, 3})
    assert parse_field("*/2", 0, 7, None, star_hi=6)[0] == frozenset({0, 2, 4, 6})
    assert parse_field("7", 0, 7, None, star_hi=6)[0] == frozenset({7})
    assert parse_field("JAN,Mar", 1, 12, {"jan": 1, "mar": 3})[0] == frozenset({1, 3})
    assert parse_field("3", 0, 59)[1] is False


@pytest.mark.parametrize("text", ["", "1,,2", "60", "5-1", "*/0", "*/x", "a", "1-", "-1", "1/", "0-70"])
def test_parse_field_errors(text):
    with pytest.raises(ValueError):
        parse_field(text, 0, 59)


@pytest.mark.parametrize("expr", ["* * * *", "* * * * * *", "61 * * * *", "* 24 * * *", "* * 0 * *",
                                  "* * * 13 *", "* * * * 8", "@never", "", "* * * foo *"])
def test_bad_expressions(expr):
    with pytest.raises(ValueError):
        Schedule(expr)


def test_next_strictly_after_and_seconds():
    s = Schedule("30 12 * * *")
    assert s.next_after(D(2024, 5, 1, 12, 30)) == D(2024, 5, 2, 12, 30)
    assert s.next_after(D(2024, 5, 1, 12, 29, 59, 999999)) == D(2024, 5, 1, 12, 30)
    assert s.next_after(D(2024, 5, 1, 12, 30, 0, 1)) == D(2024, 5, 2, 12, 30)
    assert s.next_after(D(2024, 5, 1, 12, 30, 30)) == D(2024, 5, 2, 12, 30)


def test_sunday_seven_and_names():
    for e in ("0 8 * * 7", "0 8 * * 0", "0 8 * * sun", "0 8 * * SUN"):
        assert Schedule(e).next_after(D(2024, 3, 1)) == D(2024, 3, 3, 8, 0)
    assert Schedule("0 0 1 JAN,jul *").next_after(D(2024, 2, 1)) == D(2024, 7, 1)
    assert Schedule("0 0 * * mon-fri").next_after(D(2024, 3, 8, 0, 0)) == D(2024, 3, 11)
    assert Schedule("0 0 * * 5-7").next_after(D(2024, 3, 7)) == D(2024, 3, 8)


def test_step_ranges():
    s = Schedule("10-50/20 * * * *")
    assert s.next_after(D(2024, 1, 1, 0, 0)) == D(2024, 1, 1, 0, 10)
    assert s.next_after(D(2024, 1, 1, 0, 30)) == D(2024, 1, 1, 0, 50)
    assert s.next_after(D(2024, 1, 1, 0, 50)) == D(2024, 1, 1, 1, 10)


def test_dom_or_dow_when_both_restricted():
    s = Schedule("0 0 13 * 5")                   # the 13th OR any Friday
    got = s.runs(D(2024, 9, 1), D(2024, 10, 1))
    assert [t.day for t in got] == [6, 13, 20, 27]
    assert Schedule("0 0 13 * 5").next_after(D(2024, 9, 13)) == D(2024, 9, 20)


def test_star_step_counts_as_star_so_and_semantics():
    s = Schedule("0 0 */2 * 1")                  # odd days AND monday
    got = s.runs(D(2024, 9, 1), D(2024, 10, 1))
    assert [t.day for t in got] == [9, 23]       # Mondays 2,9,16,23,30 -> odd: 9, 23 (day 1,3.. in */2 = 1,3,5..)
    s2 = Schedule("0 0 * * */3")                 # dow 0,3,6, dom '*'
    assert [t.day for t in s2.runs(D(2024, 9, 1), D(2024, 9, 8))] == [1, 4, 7]
    s3 = Schedule("0 0 15 * *")
    assert [t.day for t in s3.runs(D(2024, 9, 1), D(2024, 11, 1))] == [15, 15]


def test_month_must_match_even_with_or_rule():
    s = Schedule("0 0 13 2 5")
    got = s.runs(D(2024, 1, 1), D(2024, 4, 1))
    assert [t.month for t in got] == [2] * len(got) and [t.day for t in got] == [2, 9, 13, 16, 23]


def test_leap_day():
    s = Schedule("0 0 29 2 *")
    assert s.next_after(D(2024, 3, 1)) == D(2028, 2, 29)
    assert s.next_after(D(2096, 3, 1)) == D(2104, 2, 29)       # 2100 is not a leap year
    assert s.next_after(D(2023, 3, 1)) == D(2024, 2, 29)


def test_short_months_skipped():
    s = Schedule("0 0 31 * *")
    assert [t.month for t in s.runs(D(2024, 1, 1), D(2025, 1, 1))] == [1, 3, 5, 7, 8, 10, 12]
    assert Schedule("0 0 30 * *").next_after(D(2024, 1, 30)) == D(2024, 3, 30)


def test_never():
    s = Schedule("0 0 30 2 *")
    with pytest.raises(ValueError, match="no run within 10 years"):
        s.next_after(D(2024, 1, 1))
    assert s.runs(D(2024, 1, 1), D(2030, 1, 1)) == []


def test_year_rollover_and_fast():
    assert Schedule("59 23 31 12 *").next_after(D(2024, 12, 31, 23, 59)) == D(2025, 12, 31, 23, 59)
    assert Schedule("0 0 1 1 *").next_after(D(2024, 6, 1)) == D(2025, 1, 1)


def test_runs_bounds_and_limit():
    s = Schedule("*/30 * * * *")
    got = s.runs(D(2024, 1, 1, 0, 0), D(2024, 1, 1, 2, 0))
    assert got == [D(2024, 1, 1, 0, 0), D(2024, 1, 1, 0, 30), D(2024, 1, 1, 1, 0), D(2024, 1, 1, 1, 30)]
    assert s.runs(D(2024, 1, 1, 0, 0, 1), D(2024, 1, 1, 1, 0)) == [D(2024, 1, 1, 0, 30)]
    assert s.runs(D(2024, 1, 1, 0, 0), D(2024, 1, 1, 0, 0)) == []
    assert len(s.runs(D(2024, 1, 1), D(2025, 1, 1), limit=5)) == 5
    assert len(s.runs(D(2024, 1, 1), D(2024, 1, 3))) == 96
    assert Schedule("@hourly").runs(D(2024, 1, 1, 5, 30), D(2024, 1, 1, 8, 0)) == [D(2024, 1, 1, 6), D(2024, 1, 1, 7)]


def test_matches_ignores_seconds():
    s = Schedule("5 4 * * *")
    assert s.matches(D(2024, 1, 1, 4, 5, 59))
    assert not s.matches(D(2024, 1, 1, 4, 6))


def test_aliases():
    assert Schedule("@weekly").next_after(D(2024, 3, 3, 0, 0)) == D(2024, 3, 10)
    assert Schedule("@monthly").next_after(D(2024, 12, 15)) == D(2025, 1, 1)
    assert Schedule("  @yearly ").next_after(D(2024, 1, 1)) == D(2025, 1, 1)
