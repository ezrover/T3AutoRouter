import pytest
from scheduler import Scheduler

def test_order_by_time_then_queue():
    s = Scheduler(); log = []
    s.schedule(5, lambda: log.append("a"))
    s.schedule(2, lambda: log.append("b"))
    s.schedule(5, lambda: log.append("c"))
    s.schedule(5, lambda: log.append("d"))
    s.run_until(10)
    assert log == ["b", "a", "c", "d"]
    assert s.now == 10

def test_boundary_inclusive_and_later_kept():
    s = Scheduler(); log = []
    s.schedule(5, lambda: log.append(5))
    s.schedule(6, lambda: log.append(6))
    s.run_until(5)
    assert log == [5] and s.now == 5
    s.run_until(6)
    assert log == [5, 6]

def test_now_inside_callback():
    s = Scheduler(); seen = []
    s.schedule(3, lambda: seen.append(s.now))
    s.schedule(7, lambda: seen.append(s.now))
    s.run_until(100)
    assert seen == [3, 7] and s.now == 100

def test_recurring_no_drift():
    s = Scheduler(); seen = []
    s.every(10, lambda: seen.append(s.now))
    s.run_until(35)
    assert seen == [10, 20, 30]
    s.run_until(40)
    assert seen == [10, 20, 30, 40]

def test_first_delay():
    s = Scheduler(); seen = []
    s.every(10, lambda: seen.append(s.now), first_delay=3)
    s.run_until(25)
    assert seen == [3, 13, 23]

def test_recurring_queued_behind_earlier_queued():
    s = Scheduler(); log = []
    s.every(10, lambda: log.append("A"))
    s.schedule(20, lambda: log.append("B"))
    s.run_until(20)
    assert log == ["A", "B", "A"]
    # at t=10 only A; at t=20 B (queued at 0) precedes A (re-queued at 10)

def test_callback_schedules_zero_delay_same_call():
    s = Scheduler(); log = []
    def first():
        log.append("first")
        s.schedule(0, lambda: log.append("zero"))
        s.schedule(1, lambda: log.append("one"))
    s.schedule(4, first)
    s.schedule(4, lambda: log.append("second"))
    s.run_until(5)
    assert log == ["first", "second", "zero", "one"]

def test_cancel_pending():
    s = Scheduler(); log = []
    i = s.schedule(3, lambda: log.append("x"))
    assert s.cancel(i) is True
    assert s.cancel(i) is False
    assert s.cancel(9999) is False
    s.run_until(10)
    assert log == []

def test_cancel_after_run_is_false():
    s = Scheduler()
    i = s.schedule(1, lambda: None)
    s.run_until(2)
    assert s.cancel(i) is False

def test_cancel_recurring_from_own_callback():
    s = Scheduler(); count = []
    box = {}
    def tick():
        count.append(s.now)
        if len(count) == 3:
            assert s.cancel(box["id"]) is True
    box["id"] = s.every(5, tick)
    s.run_until(100)
    assert count == [5, 10, 15]

def test_cancel_other_from_callback():
    s = Scheduler(); log = []
    b = s.schedule(8, lambda: log.append("b"))
    s.schedule(4, lambda: s.cancel(b))
    s.run_until(20)
    assert log == []

def test_errors():
    s = Scheduler()
    with pytest.raises(ValueError):
        s.schedule(-1, lambda: None)
    with pytest.raises(ValueError):
        s.every(0, lambda: None)
    with pytest.raises(ValueError):
        s.every(-3, lambda: None)
    s.run_until(10)
    with pytest.raises(ValueError):
        s.run_until(5)
    s.run_until(10)   # same time is fine

def test_schedule_relative_to_now():
    s = Scheduler(); seen = []
    s.run_until(50)
    s.schedule(5, lambda: seen.append(s.now))
    s.run_until(54)
    assert seen == []
    s.run_until(55)
    assert seen == [55]
