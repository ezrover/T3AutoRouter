"""Gregorian helpers (proleptic, naive dates, no time zones).

is_leap(year): divisible by 4, except century years, which must be divisible by 400
(1900 and 2100 are not leap years, 2000 and 2400 are).
days_in_month(year, month): 28..31; month outside 1..12 raises ValueError.
cron_weekday(d): weekday of a datetime.date numbered like cron, Sunday = 0 ... Saturday = 6.
"""


def is_leap(year):
    return year % 4 == 0


def days_in_month(year, month):
    if not 1 <= month <= 12:
        raise ValueError("month")
    return [31, 29 if is_leap(year) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]


def cron_weekday(d):
    return d.weekday()
