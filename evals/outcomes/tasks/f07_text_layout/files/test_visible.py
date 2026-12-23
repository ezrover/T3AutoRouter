from table import render_table
from width import str_width
from wrap import wrap


def test_wrap_ascii():
    assert wrap("the quick brown fox", 10) == ["the quick", "brown fox"]
    assert wrap("  ", 10) == []


def test_ascii_table():
    assert render_table([["a", "b"]], [3, 3]) == "+-----+-----+\n| a   | b   |\n+-----+-----+"


def test_width_ascii():
    assert str_width("hello") == 5
