from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

_MAX_STEPS = 100000


def _candidates(start, freq, interval, byweekday):
    if freq == "daily":
        k = 0
        while True:
            yield start + timedelta(days=k * interval)
            k += 1
    elif freq == "weekly":
        days = sorted(set(byweekday if byweekday else [start.weekday()]))
        monday = start - timedelta(days=start.weekday())
        k = 0
        while True:
            week = monday + timedelta(weeks=k * interval)
            for wd in days:
                cand = week + timedelta(days=wd)
                if cand >= start:
                    yield cand
            k += 1
    else:  # monthly
        k = 0
        while True:
            idx = start.year * 12 + (start.month - 1) + k * interval
            y, m = divmod(idx, 12)
            try:
                yield start.replace(year=y, month=m + 1)
            except ValueError:
                pass
            k += 1


def expand(start, tz, freq, interval=1, count=None, until=None, byweekday=None, exdates=()):
    if freq not in ("daily", "weekly", "monthly"):
        raise ValueError(f"unknown freq: {freq!r}")
    if interval < 1:
        raise ValueError("interval must be >= 1")
    if (count is None) == (until is None):
        raise ValueError("give exactly one of count or until")
    zone = ZoneInfo(tz)
    ex = set(exdates)
    local = []
    for i, cand in enumerate(_candidates(start, freq, interval, byweekday)):
        if i > _MAX_STEPS:
            break
        if count is not None and len(local) >= count:
            break
        if until is not None and cand > until:
            break
        local.append(cand)
    out = []
    for cand in local:
        if cand in ex:
            continue
        out.append(cand.replace(tzinfo=zone).astimezone(timezone.utc))
    return sorted(out)
