import pytest
from calc import evaluate, CalcError


def test_basic():
    assert evaluate("1 + 2 * 3") == 7
    assert evaluate("(1 + 2) * 3") == 9
    assert evaluate("-4 + x", {"x": 10}) == 6


def test_errors():
    with pytest.raises(CalcError):
        evaluate("1 / 0")
