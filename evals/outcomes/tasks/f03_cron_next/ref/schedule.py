"""Five-field cron schedules over naive datetimes: "minute hour dom month dow".

Fields: minute 0-59, hour 0-23, dom 1-31, month 1-12 (or jan..dec), dow 0-7
(or sun..sat; 0 and 7 both mean Sunday). Aliases: @hourly = "0 * * * *",
@daily = "0 0 * * *", @weekly = "0 0 * * 0", @monthly = "0 0 1 * *",
@yearly = "0 0 1 1 *". Anything else (wrong field count, bad field) is ValueError.

Day rule: a day field is "starred" when its text begins with '*' ("*", "*/2").
When BOTH dom and dow are starred, or exactly one is, the day must satisfy
both fields (a starred field accepts what its values accept, so this is the
ordinary AND). When NEITHER is starred the day matches if EITHER field matches
("0 0 13 * 5" fires on the 13th and on every Friday). The month field must
always match.

matches(t): t's minute, hour, day and month fit; seconds are ignored.
next_after(t): the earliest firing time STRICTLY after t, a whole minute with
    second = microsecond = 0. It searches at most 10 years ahead and raises
    ValueError("no run within 10 years") otherwise (e.g. "0 0 30 2 *"). Days
    that do not exist (Feb 30, Apr 31, Feb 29 in a non-leap year) never match.
runs(start, end, limit=1000): firing times t with start <= t < end, ascending,
    at most `limit` of them; [] when the schedule never fires.
"""
import datetime as dt

from calendar_util import cron_weekday, days_in_month
from fields import DAYS, MONTHS, parse_field

ALIASES = {"@hourly": "0 * * * *", "@daily": "0 0 * * *", "@weekly": "0 0 * * 0",
           "@monthly": "0 0 1 * *", "@yearly": "0 0 1 1 *"}


class Schedule:
    def __init__(self, expr):
        parts = ALIASES.get(expr.strip(), expr).split()
        if len(parts) != 5:
            raise ValueError("need 5 fields")
        self.minutes, _ = parse_field(parts[0], 0, 59)
        self.hours, _ = parse_field(parts[1], 0, 23)
        self.doms, self.dom_star = parse_field(parts[2], 1, 31)
        self.months, _ = parse_field(parts[3], 1, 12, MONTHS)
        dows, self.dow_star = parse_field(parts[4], 0, 7, DAYS, star_hi=6)
        self.dows = frozenset(d % 7 for d in dows)

    def _day_ok(self, d):
        if d.month not in self.months:
            return False
        dom = d.day in self.doms
        dow = cron_weekday(d) in self.dows
        if self.dom_star or self.dow_star:
            return dom and dow
        return dom or dow

    def matches(self, t):
        return t.minute in self.minutes and t.hour in self.hours and self._day_ok(t.date())

    def next_after(self, t):
        start = t.replace(second=0, microsecond=0) + dt.timedelta(minutes=1)
        day = start.date()
        for i in range(3660):
            d = day + dt.timedelta(days=i)
            if d.day > days_in_month(d.year, d.month) or not self._day_ok(d):
                continue
            for h in sorted(self.hours):
                for m in sorted(self.minutes):
                    c = dt.datetime(d.year, d.month, d.day, h, m)
                    if c >= start:
                        return c
        raise ValueError("no run within 10 years")

    def runs(self, start, end, limit=1000):
        out = []
        try:
            t = self.next_after(start - dt.timedelta(microseconds=1))
            while t < end and len(out) < limit:
                out.append(t)
                t = self.next_after(t)
        except ValueError:
            pass
        return out
