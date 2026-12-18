import datetime as dt

from schedule import Schedule


def test_basic_next():
    s = Schedule("*/15 9-17 * * *")
    assert s.next_after(dt.datetime(2024, 3, 1, 9, 7)) == dt.datetime(2024, 3, 1, 9, 15)
    assert s.next_after(dt.datetime(2024, 3, 1, 17, 50)) == dt.datetime(2024, 3, 2, 9, 0)


def test_alias():
    assert Schedule("@daily").next_after(dt.datetime(2024, 3, 1, 0, 0)) == dt.datetime(2024, 3, 2)
