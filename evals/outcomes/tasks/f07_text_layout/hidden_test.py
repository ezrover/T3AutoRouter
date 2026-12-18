import pytest

from table import render_table
from width import char_width, str_width
from wrap import wrap


def test_char_width():
    assert [char_width(c) for c in "a é 日 Ａ ｱ".split()] == [1, 1, 2, 2, 1]
    assert char_width("́") == 0 and char_width("​") == 0 and char_width("‍") == 0
    assert char_width(" ") == 1 and char_width("\n") == 0 and char_width("\x07") == 0
    assert char_width("한") == 2 and char_width("，") == 2


def test_str_width():
    assert str_width("hello") == 5
    assert str_width("日本́x") == 5
    assert str_width("ab\tc") == 5
    assert str_width("\t", 3) == 1
    assert str_width("\t") == 4 and str_width("\t\t") == 8 and str_width("abcd\t") == 8
    assert str_width("日\t") == 4
    assert str_width("ab", 5) == 2
    assert str_width("\t", 4) == 4


@pytest.mark.parametrize("text,width,want", [
    ("the quick brown fox jumps", 10, ["the quick", "brown fox", "jumps"]),
    ("  hello \n\t world  ", 20, ["hello world"]),
    ("   ", 5, []),
    ("", 5, []),
    ("well-known state-of-the-art tools", 10, ["well-known", "state-of-", "the-art", "tools"]),
    ("a-b c--d e-1 x-y-z", 3, ["a-b", "c--", "d", "e-1", "x-", "y-z"]),
    ("a-b c--d e-1 x-y-z", 5, ["a-b", "c--d", "e-1", "x-y-z"]),
    ("你好世界，欢迎光临本店", 8, ["你好世", "界，欢迎", "光临本店"]),
    ("你好 world 你好世界", 7, ["你好", "world", "你好世", "界"]),
    ("a 你好吗", 3, ["a", "你", "好", "吗"]),
    ("ab 你好吗", 4, ["ab", "你好", "吗"]),
    ("「你好」", 4, ["「你", "好」"]),
    ("你好，", 4, ["你", "好，"]),
    ("你「好", 3, ["你", "「", "好"]),
    ("x y z", 3, ["x y", "z"]),
    ("café au lait", 6, ["café", "au", "lait"]),
    ("ééééé", 3, ["ééé", "éé"]),
    ("abcdefghijklmnopqrstuvwxyz", 10, ["abcdefghij", "klmnopqrst", "uvwxyz"]),
    ("ab　cd", 3, ["ab", "cd"]),
])
def test_wrap(text, width, want):
    got = wrap(text, width)
    assert got == want
    assert all(str_width(l) <= width for l in got)


def test_wrap_indents_measured_by_display_width():
    assert wrap("abcdefghijklmnopqrstuvwxyz", 10, "> ", "  ") == ["> abcdefgh", "  ijklmnop", "  qrstuvwx", "  yz"]
    assert wrap("one two three four five", 14, "\t", "\t\t") == ["\tone two", "\t\tthree", "\t\tfour", "\t\tfive"]
    assert wrap("abc", 4, "  ") == ["  ab", "c"]
    assert wrap("你好吗", 6, "你") == ["你你好", "吗"]


@pytest.mark.parametrize("args", [("abc", 3, "  "), ("abc", 1), ("abc", 5, "", "    "), ("abc", 2.5), ("abc", "5"), ("abc", 3, "\t")])
def test_wrap_bad_width(args):
    with pytest.raises(ValueError):
        wrap(*args)


def test_wrap_does_not_mutate_and_lines_never_end_in_space():
    got = wrap("aa bb cc dd ee ff", 5)
    assert got == ["aa bb", "cc dd", "ee ff"]
    assert all(l == l.rstrip() for l in got)


def test_table_ascii_and_alignment():
    rows = [["Name", "说明"], ["a b c d e", "一二三四五六"], ["", ""]]
    want = "\n".join([
        "+-------+--------+",
        "| Name  |   说明 |",
        "+-------+--------+",
        "| a b c | 一二三 |",
        "|  d e  | 四五六 |",
        "+-------+--------+",
        "|       |        |",
        "+-------+--------+",
    ])
    assert render_table(rows, [5, 6], "^>") == want


def test_table_defaults_and_padding_by_display_width():
    got = render_table([["日本", "ab"], ["x", "é"]], [6, 3])
    assert got == "\n".join([
        "+--------+-----+",
        "| 日本   | ab  |",
        "+--------+-----+",
        "| x      | é   |",
        "+--------+-----+",
    ])
    assert render_table([["ab"]], [4], ">") == "+------+\n|   ab |\n+------+"
    assert render_table([["ab", "cd"]], [4, 4], "^") == "+------+------+\n|  ab  | cd   |\n+------+------+"
    assert render_table([["a", "b"]], [3, 3], "") == "+-----+-----+\n| a   | b   |\n+-----+-----+"


def test_table_errors_and_empty():
    assert render_table([], [3, 3]) == ""
    with pytest.raises(ValueError):
        render_table([["a"]], [3, 3])
    with pytest.raises(ValueError):
        render_table([["a", "b"]], [3, 3], "<x")
    with pytest.raises(ValueError):
        render_table([["a", "b"], ["c"]], [3, 3])
    assert render_table([["a", "b"]], [3, 3], "<") == "+-----+-----+\n| a   | b   |\n+-----+-----+"


def test_table_wraps_wide_cells_within_width():
    got = render_table([["你好世界"]], [4]).split("\n")
    assert got == ["+------+", "| 你好 |", "| 世界 |", "+------+"]
    assert all(str_width(l) == 8 for l in got)
