"""Working-day arithmetic on datetime.date values.

A workday is Monday to Friday and not in `holidays` (any container of dates).

is_workday(d, holidays=()) -> bool
add_workdays(start, n, holidays=()) -> date
  n > 0: the n-th workday strictly after start. n < 0: the |n|-th workday strictly
  before start. n == 0: start itself, even if it is not a workday.
workdays_between(a, b, holidays=()) -> int
  Number of workdays d with a <= d < b. 0 when b <= a.
"""


def is_workday(d, holidays=()):
    raise NotImplementedError


def add_workdays(start, n, holidays=()):
    raise NotImplementedError


def workdays_between(a, b, holidays=()):
    raise NotImplementedError
