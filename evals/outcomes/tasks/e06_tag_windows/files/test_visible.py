import pytest
from logparse import parse_lines, Event
from windows import shortest_window
from report import tightest_by_service


def E(ts, tag):
    return Event(ts, "s", tag)


def test_parse():
    ev = parse_lines(["# c", "", "5 api db_timeout slow query", "7 web retry"])
    assert ev == [Event(5, "api", "db_timeout"), Event(7, "web", "retry")]


def test_parse_errors():
    with pytest.raises(ValueError, match="line 2"):
        parse_lines(["1 a b", "x a b"])
    with pytest.raises(ValueError, match="line 1"):
        parse_lines(["1 a"])


def test_window():
    ev = [E(0, "a"), E(1, "x"), E(5, "b"), E(6, "a"), E(7, "b")]
    assert shortest_window(ev, ["a", "b"]) == (2, 3)
    assert shortest_window(ev, ["a", "zzz"]) is None
    with pytest.raises(ValueError):
        shortest_window(ev, [])


def test_report():
    lines = ["1 b a", "2 b b", "3 a a", "10 a b", "11 a a"]
    assert tightest_by_service(lines, {"a", "b"}) == {"a": (10, 11), "b": (1, 2)}
