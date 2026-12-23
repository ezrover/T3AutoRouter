"""Working-day arithmetic on datetime.date values.

A workday is Monday to Friday and not in `holidays` (any container of dates).

is_workday(d, holidays=()) -> bool
add_workdays(start, n, holidays=()) -> date
  n > 0: the n-th workday strictly after start. n < 0: the |n|-th workday strictly
  before start. n == 0: start itself, even if it is not a workday.
workdays_between(a, b, holidays=()) -> int
  Number of workdays d with a <= d < b. 0 when b <= a.
"""
from datetime import timedelta


def is_workday(d, holidays=()):
    return d.weekday() < 5 and d not in holidays


def add_workdays(start, n, holidays=()):
    step = timedelta(days=1 if n > 0 else -1)
    cur = start
    left = abs(n)
    while left:
        cur += step
        if is_workday(cur, holidays):
            left -= 1
    return cur


def workdays_between(a, b, holidays=()):
    count = 0
    cur = a
    while cur < b:
        if is_workday(cur, holidays):
            count += 1
        cur += timedelta(days=1)
    return count
