from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

OPEN_HOUR = 9
CLOSE_HOUR = 17


def _local(dt_utc, tz_name):
    if dt_utc.tzinfo is None or dt_utc.utcoffset() is None:
        raise ValueError("naive datetime")
    return dt_utc.astimezone(ZoneInfo(tz_name))


def is_open(dt_utc, tz_name):
    loc = _local(dt_utc, tz_name)
    return loc.weekday() < 5 and OPEN_HOUR <= loc.hour < CLOSE_HOUR


def next_open(dt_utc, tz_name):
    if is_open(dt_utc, tz_name):
        return dt_utc.astimezone(timezone.utc)
    zone = ZoneInfo(tz_name)
    loc = _local(dt_utc, tz_name)
    day = loc.date()
    if loc.weekday() < 5 and loc.hour < OPEN_HOUR:
        pass  # today, before opening
    else:
        day = day + timedelta(days=1)
    while day.weekday() >= 5:
        day = day + timedelta(days=1)
    opening = datetime(day.year, day.month, day.day, OPEN_HOUR, tzinfo=zone)
    return opening.astimezone(timezone.utc)
