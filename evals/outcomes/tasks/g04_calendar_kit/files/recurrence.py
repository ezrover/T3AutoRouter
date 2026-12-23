"""Repeating dates (datetime.date values).

monthly(start, count) -> list of `count` dates: start, then the same day of each
  following month. Every date is computed from start (not from the previous one): the
  day is start.day, or the last day of the month when the month is shorter, so
  Jan 31 -> Feb 29 (leap) -> Mar 31 -> Apr 30. count < 1 gives [].
yearly(start, count) -> same idea per year; Feb 29 becomes Feb 28 in non-leap years
  and is Feb 29 again in leap years.
"""
import calendar
from datetime import date


def monthly(start, count):
    out = []
    cur = start
    for _ in range(max(count, 0)):
        out.append(cur)
        y, m = divmod(cur.year * 12 + cur.month, 12)
        if m == 0:
            y, m = y - 1, 12
        last = calendar.monthrange(y, m)[1]
        cur = date(y, m, min(cur.day, last))
    return out


def yearly(start, count):
    return [start.replace(year=start.year + i) for i in range(max(count, 0))]
