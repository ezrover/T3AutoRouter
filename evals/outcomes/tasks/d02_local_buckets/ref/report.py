"""Per-user activity reports in the user's local calendar.

daily_counts(log, user, first, last): dict mapping every local date from
`first` to `last` inclusive (datetime.date values, in the user's timezone) to
the number of that user's events on that local date; days without events map to 0.

weekly_counts(log, user, first, last): same range, but keyed by the Monday of
the local ISO week, and only for weeks that overlap [first, last]; the value
counts events whose local date lies in [first, last] (events outside the range
are never counted, even when they fall in a week that is reported).
"""
from buckets import days_between, local_day, week_start


def daily_counts(log, user, first, last):
    off = log.offset_of(user)
    counts = {d: 0 for d in days_between(first, last)}
    for ts, _kind in log.events_for(user):
        d = local_day(ts, off)
        if d in counts:
            counts[d] += 1
    return counts


def weekly_counts(log, user, first, last):
    off = log.offset_of(user)
    weeks = {week_start(d): 0 for d in days_between(first, last)}
    for ts, _kind in log.events_for(user):
        d = local_day(ts, off)
        if first <= d <= last:
            weeks[week_start(d)] += 1
    return weeks
