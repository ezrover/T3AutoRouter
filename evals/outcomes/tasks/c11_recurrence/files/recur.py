from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def expand(start, tz, freq, interval=1, count=None, until=None, byweekday=None, exdates=()):
    base = start.replace(tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)
    if freq == "daily":
        step = timedelta(days=interval)
    elif freq == "weekly":
        step = timedelta(weeks=interval)
    else:
        raise ValueError(freq)
    out = []
    cur = base
    while len(out) < count:
        out.append(cur)
        cur += step
    return out
