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


def _add_months(start, k):
    y, m0 = divmod(start.year * 12 + start.month - 1 + k, 12)
    m = m0 + 1
    return date(y, m, min(start.day, calendar.monthrange(y, m)[1]))


def monthly(start, count):
    return [_add_months(start, i) for i in range(max(count, 0))]


def yearly(start, count):
    return [_add_months(start, 12 * i) for i in range(max(count, 0))]
