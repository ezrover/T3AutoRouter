from datetime import date, datetime, timezone

from report import daily_counts
from store import EventLog
from tzparse import parse_offset


def ts(y, m, d, h=0, mi=0):
    return int(datetime(y, m, d, h, mi, tzinfo=timezone.utc).timestamp())


def test_parse_basic():
    assert parse_offset("Z") == 0
    assert parse_offset("+02:00") == 120
    assert parse_offset("-05") == -300


def test_daily_utc_user():
    log = EventLog()
    log.add(ts(2024, 3, 1, 10), "ann")
    log.add(ts(2024, 3, 1, 23), "ann")
    log.add(ts(2024, 3, 2, 1), "ann")
    c = daily_counts(log, "ann", date(2024, 3, 1), date(2024, 3, 3))
    assert c == {date(2024, 3, 1): 2, date(2024, 3, 2): 1, date(2024, 3, 3): 0}
