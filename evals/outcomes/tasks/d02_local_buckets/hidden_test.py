from datetime import date, datetime, timezone

import pytest
from buckets import local_day, week_start
from report import daily_counts, weekly_counts
from store import EventLog
from tzparse import parse_offset


def ts(y, m, d, h=0, mi=0):
    return int(datetime(y, m, d, h, mi, tzinfo=timezone.utc).timestamp())


@pytest.mark.parametrize("text,want", [
    ("Z", 0), ("+05:30", 330), ("-03:30", -210), ("-12:00", -720), ("+14:00", 840),
    ("+14", 840), ("-00:30", -30), ("+00:00", 0), ("-09", -540),
])
def test_parse_ok(text, want):
    assert parse_offset(text) == want


@pytest.mark.parametrize("text", ["+14:30", "-12:30", "-13:00", "+15", "05:30", "+0530",
                                  " +05:30", "+05:60", "+5:30", "z", "", "+05:30 "])
def test_parse_bad(text):
    with pytest.raises(ValueError):
        parse_offset(text)


def test_local_day_across_midnight():
    t = ts(2024, 3, 1, 20, 0)          # 20:00 UTC
    assert local_day(t, 330) == date(2024, 3, 2)   # 01:30 next day
    assert local_day(t, 240) == date(2024, 3, 2)   # 00:00 next day
    assert local_day(t, 239) == date(2024, 3, 1)
    assert local_day(ts(2024, 3, 1, 2, 0), -210) == date(2024, 2, 29)  # 22:30 prev day (leap)
    assert local_day(ts(2024, 3, 1, 3, 30), -210) == date(2024, 3, 1)


def test_week_start():
    assert week_start(date(2024, 3, 3)) == date(2024, 2, 26)   # Sunday
    assert week_start(date(2024, 3, 4)) == date(2024, 3, 4)    # Monday


def test_daily_india_late_evening():
    log = EventLog()
    log.set_timezone("ravi", "+05:30")
    log.add(ts(2024, 3, 1, 18, 29), "ravi")   # 23:59 local on 1st
    log.add(ts(2024, 3, 1, 18, 30), "ravi")   # 00:00 local on 2nd
    log.add(ts(2024, 3, 1, 5, 0), "ravi")     # 10:30 local on 1st
    c = daily_counts(log, "ravi", date(2024, 3, 1), date(2024, 3, 2))
    assert c == {date(2024, 3, 1): 2, date(2024, 3, 2): 1}


def test_daily_newfoundland():
    log = EventLog()
    log.set_timezone("jo", "-03:30")
    log.add(ts(2024, 3, 2, 3, 29), "jo")   # 23:59 on 1st local
    log.add(ts(2024, 3, 2, 3, 30), "jo")   # 00:00 on 2nd local
    c = daily_counts(log, "jo", date(2024, 3, 1), date(2024, 3, 2))
    assert c == {date(2024, 3, 1): 1, date(2024, 3, 2): 1}


def test_daily_range_edges_are_local():
    log = EventLog()
    log.set_timezone("kim", "+09:00")
    log.add(ts(2024, 3, 1, 15, 30), "kim")   # local 2024-03-02 00:30 -> inside
    log.add(ts(2024, 3, 3, 14, 59), "kim")   # local 2024-03-03 23:59 -> inside
    log.add(ts(2024, 3, 3, 15, 0), "kim")    # local 2024-03-04 -> outside
    log.add(ts(2024, 3, 1, 14, 59), "kim")   # local 2024-03-01 -> outside
    c = daily_counts(log, "kim", date(2024, 3, 2), date(2024, 3, 3))
    assert c == {date(2024, 3, 2): 1, date(2024, 3, 3): 1}


def test_daily_other_users_ignored_and_empty_range():
    log = EventLog()
    log.add(ts(2024, 3, 1, 1), "a")
    log.add(ts(2024, 3, 1, 1), "b")
    assert daily_counts(log, "a", date(2024, 3, 1), date(2024, 3, 1)) == {date(2024, 3, 1): 1}
    assert daily_counts(log, "a", date(2024, 3, 2), date(2024, 3, 1)) == {}


def test_weekly_auckland_sunday_night():
    log = EventLog()
    log.set_timezone("nz", "+13:00")
    # Sunday 2024-03-03 20:00 UTC = Monday 2024-03-04 09:00 local -> next week
    log.add(ts(2024, 3, 3, 20), "nz")
    # Sunday 2024-03-03 10:59 UTC = Sunday 23:59 local -> previous week
    log.add(ts(2024, 3, 3, 10, 59), "nz")
    w = weekly_counts(log, "nz", date(2024, 2, 26), date(2024, 3, 10))
    assert w == {date(2024, 2, 26): 1, date(2024, 3, 4): 1}


def test_weekly_negative_offset_and_range_clipping():
    log = EventLog()
    log.set_timezone("la", "-08:00")
    log.add(ts(2024, 3, 4, 7, 59), "la")    # Sunday 23:59 local (Mar 3)
    log.add(ts(2024, 3, 4, 8, 0), "la")     # Monday 00:00 local
    log.add(ts(2024, 3, 6, 12), "la")
    # range starts Wednesday Mar 6 local: only the third event counts, week of Mar 4 reported
    w = weekly_counts(log, "la", date(2024, 3, 6), date(2024, 3, 6))
    assert w == {date(2024, 3, 4): 1}


def test_weekly_covers_all_overlapping_weeks_with_zero():
    log = EventLog()
    w = weekly_counts(log, "x", date(2024, 2, 28), date(2024, 3, 12))
    assert w == {date(2024, 2, 26): 0, date(2024, 3, 4): 0, date(2024, 3, 11): 0}


def test_set_timezone_rejects_bad():
    log = EventLog()
    with pytest.raises(ValueError):
        log.set_timezone("u", "+15:00")
