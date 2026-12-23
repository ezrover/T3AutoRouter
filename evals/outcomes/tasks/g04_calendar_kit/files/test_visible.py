from datetime import date

import durations
import icsfold
import recurrence
import slots
import workdays


def test_durations():
    assert durations.parse_duration("1m30s") == 90
    assert durations.format_duration(3600) == "1h"


def test_recurrence():
    assert recurrence.monthly(date(2023, 1, 15), 2) == [date(2023, 1, 15), date(2023, 2, 15)]


def test_workdays():
    assert workdays.add_workdays(date(2024, 3, 8), 1) == date(2024, 3, 11)


def test_slots():
    assert slots.free_slots([(60, 120)], 0, 180, 30) == [(0, 60), (120, 180)]


def test_fold():
    assert icsfold.fold("abcdef", 5) == "abcde\r\n f"
