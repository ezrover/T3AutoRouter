import pytest
from bus import EventBus

def test_basic_order_and_count():
    b = EventBus(); log = []
    b.on("x", lambda v: log.append(("a", v)))
    b.on("x", lambda v: log.append(("b", v)))
    assert b.emit("x", 1) == 2
    assert log == [("a", 1), ("b", 1)]
    assert b.emit("nothing") == 0

def test_kwargs():
    b = EventBus(); got = []
    b.on("x", lambda a, k=None: got.append((a, k)))
    b.emit("x", 1, k=2)
    assert got == [(1, 2)]

def test_once_runs_once():
    b = EventBus(); log = []
    def h(): log.append("h")
    b.once("x", h)
    assert b.emit("x") == 1
    assert b.emit("x") == 0
    assert log == ["h"]

def test_self_unsubscribe_does_not_skip_next():
    b = EventBus(); log = []
    def a():
        log.append("a"); b.off("x", a)
    def c(): log.append("c")
    b.on("x", a); b.on("x", c)
    b.emit("x"); b.emit("x")
    assert log == ["a", "c", "c"]

def test_once_does_not_skip_next():
    b = EventBus(); log = []
    b.once("x", lambda: log.append("1"))
    b.on("x", lambda: log.append("2"))
    b.once("x", lambda: log.append("3"))
    b.emit("x")
    assert log == ["1", "2", "3"]

def test_removed_by_earlier_handler_not_called():
    b = EventBus(); log = []
    def second(): log.append("second")
    def first():
        log.append("first"); b.off("x", second)
    b.on("x", first); b.on("x", second)
    assert b.emit("x") == 1
    assert log == ["first"]

def test_added_during_emit_runs_next_time():
    b = EventBus(); log = []
    def late(): log.append("late")
    def first():
        log.append("first")
        if "added" not in log:
            log.append("added"); b.on("x", late)
    b.on("x", first)
    assert b.emit("x") == 1
    assert log == ["first", "added"]
    assert b.emit("x") == 2
    assert log == ["first", "added", "first", "late"]

def test_once_reentrant_emit():
    b = EventBus(); log = []
    def h():
        log.append("h")
        b.emit("x")
    b.once("x", h)
    b.emit("x")
    assert log == ["h"]

def test_exceptions_run_all_then_first_raised():
    b = EventBus(); log = []
    def bad1(): log.append("bad1"); raise KeyError("one")
    def bad2(): log.append("bad2"); raise ValueError("two")
    b.on("x", bad1); b.on("x", lambda: log.append("ok")); b.on("x", bad2)
    with pytest.raises(KeyError):
        b.emit("x")
    assert log == ["bad1", "ok", "bad2"]

def test_once_with_exception_is_consumed():
    b = EventBus(); log = []
    def bad(): log.append("bad"); raise RuntimeError("x")
    b.once("x", bad)
    with pytest.raises(RuntimeError):
        b.emit("x")
    assert b.emit("x") == 0
    assert log == ["bad"]

def test_same_fn_twice_and_off_removes_earliest_only():
    b = EventBus(); log = []
    def h(): log.append("h")
    b.on("x", h); b.on("x", h)
    assert b.emit("x") == 2
    b.off("x", h)
    assert b.emit("x") == 1
    b.off("x", h); b.off("x", h)
    assert b.emit("x") == 0

def test_off_on_once_by_original_fn():
    b = EventBus(); log = []
    def h(): log.append("h")
    b.once("x", h)
    b.off("x", h)
    assert b.emit("x") == 0 and log == []

def test_off_unknown_is_noop():
    b = EventBus()
    b.off("nope", print)
    def h(): pass
    b.on("x", h)
    b.off("x", print)
    assert b.emit("x") == 1

def test_events_independent():
    b = EventBus(); log = []
    b.on("a", lambda: log.append("a")); b.on("b", lambda: log.append("b"))
    b.emit("a")
    assert log == ["a"]
