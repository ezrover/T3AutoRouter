import pytest
from errors import CycleError, UndefinedCell
from sheet import Sheet


def test_basic():
    s = Sheet()
    s.set("a", 2)
    s.define("b", ["a"], lambda a: a * 10)
    assert s.get("b") == 20
    s.set("a", 3)
    assert s.get("b") == 30


def test_cycle():
    s = Sheet()
    s.define("a", ["b"], lambda b: b)
    with pytest.raises(CycleError):
        s.define("b", ["a"], lambda a: a)


def test_undefined():
    s = Sheet()
    with pytest.raises(UndefinedCell):
        s.get("zz")
