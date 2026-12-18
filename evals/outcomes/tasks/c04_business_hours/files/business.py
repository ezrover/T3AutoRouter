from datetime import datetime, timedelta, timezone

OPEN_HOUR = 9
CLOSE_HOUR = 17


def is_open(dt_utc, tz_name):
    return dt_utc.weekday() < 5 and OPEN_HOUR <= dt_utc.hour < CLOSE_HOUR


def next_open(dt_utc, tz_name):
    t = dt_utc
    while not is_open(t, tz_name):
        t = (t + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    return t
