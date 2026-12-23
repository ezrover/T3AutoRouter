"""Calendar helpers. Timestamps are integer UNIX seconds (UTC); offsets are
minutes east of UTC. All "local" values are wall-clock values for that offset."""
from datetime import date, datetime, timedelta, timezone


def local_day(ts: int, offset_min: int) -> date:
    """Local calendar date of the instant `ts`."""
    utc_day = datetime.fromtimestamp(ts, timezone.utc).date()
    return utc_day + timedelta(minutes=offset_min)


def week_start(day: date) -> date:
    """Monday of the ISO week containing `day`."""
    return day - timedelta(days=day.weekday())


def days_between(start: date, end: date):
    """Every date from start to end, both inclusive (empty if end < start)."""
    out, d = [], start
    while d <= end:
        out.append(d)
        d += timedelta(days=1)
    return out
