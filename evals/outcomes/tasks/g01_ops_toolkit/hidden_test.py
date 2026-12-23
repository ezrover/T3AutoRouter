import pytest

import cronfield
import inicfg
import money
import wrap


# ---- part 1: money
@pytest.mark.parametrize("text,want", [
    ("$1,234.50", 123450), ("1234", 123400), ("  $0.05 ", 5), ("1.5", 150), ("-$5", -500),
    ("$-5", -500), ("(12.00)", -1200), ("-0", 0), ("1,000,000.99", 100000099), ("$999", 99900),
])
def test_part1_parse(text, want):
    assert money.parse_money(text) == want


@pytest.mark.parametrize("text", [
    "", "$", "12,34", "1,2345", ",123", "1,23,456", ".5", "5.", "1.234", "-$-5", "(-5)", "--5",
    "$$5", "5$", "1 000", "abc", "()", "١٢", "(5", "1e3",
])
def test_part1_parse_rejects(text):
    with pytest.raises(ValueError):
        money.parse_money(text)


@pytest.mark.parametrize("cents,want", [
    (0, "$0.00"), (5, "$0.05"), (123450, "$1,234.50"), (-123450, "-$1,234.50"),
    (100000000, "$1,000,000.00"), (-1, "-$0.01"), (99999, "$999.99"), (100000, "$1,000.00"),
])
def test_part1_format(cents, want):
    assert money.format_money(cents) == want


def test_part1_roundtrip():
    for c in (0, 1, 99, 100, 123456789, -42, -100000):
        assert money.parse_money(money.format_money(c)) == c


# ---- part 2: cron field
@pytest.mark.parametrize("spec,lo,hi,want", [
    ("*", 0, 5, [0, 1, 2, 3, 4, 5]),
    ("*", 1, 12, list(range(1, 13))),
    ("*/15", 0, 59, [0, 15, 30, 45]),
    ("*/2", 1, 7, [1, 3, 5, 7]),
    ("1-5", 0, 59, [1, 2, 3, 4, 5]),
    ("10/20", 0, 59, [10, 30, 50]),
    ("5", 0, 59, [5]),
    ("0-30/10", 0, 59, [0, 10, 20, 30]),
    ("1-3,2-5,9", 0, 59, [1, 2, 3, 4, 5, 9]),
    ("59", 0, 59, [59]),
    ("7-7", 0, 59, [7]),
    ("*/100", 0, 59, [0]),
    ("3/1", 0, 6, [3, 4, 5, 6]),
])
def test_part2_cron(spec, lo, hi, want):
    assert cronfield.parse_field(spec, lo, hi) == want


@pytest.mark.parametrize("spec,lo,hi", [
    ("", 0, 59), ("1,,2", 0, 59), ("60", 0, 59), ("0", 1, 12), ("5-3", 0, 59), ("1-60", 0, 59),
    ("*/0", 0, 59), ("*/-1", 0, 59), ("x", 0, 59), ("1-", 0, 59), ("1.5", 0, 59), ("13/2", 1, 12),
])
def test_part2_cron_rejects(spec, lo, hi):
    with pytest.raises(ValueError):
        cronfield.parse_field(spec, lo, hi)


# ---- part 3: wrap
def test_part3_basic():
    assert wrap.wrap("aa bb cc", 5) == ["aa bb", "cc"]
    assert wrap.wrap("aa bb", 5) == ["aa bb"]
    assert wrap.wrap("aa bbb", 5) == ["aa", "bbb"]
    assert wrap.wrap("the quick brown fox jumps", 10) == ["the quick", "brown fox", "jumps"]


def test_part3_empty_and_width():
    assert wrap.wrap("", 5) == []
    assert wrap.wrap("  \n \n ", 5) == []
    with pytest.raises(ValueError):
        wrap.wrap("x", 0)
    assert wrap.wrap("abc", 1) == ["a", "b", "c"]


def test_part3_paragraphs():
    assert wrap.wrap("one two\nthree\n\nfour\n  \n\n\nfive", 20) == ["one two three", "", "four", "", "five"]
    assert wrap.wrap("\n\nhello\n\n", 20) == ["hello"]
    assert wrap.wrap("a   b\t c", 20) == ["a b c"]


def test_part3_long_words():
    assert wrap.wrap("abcdefghij", 4) == ["abcd", "efgh", "ij"]
    assert wrap.wrap("x abcdefghij y", 4) == ["x", "abcd", "efgh", "ij y"]
    assert wrap.wrap("x abcdefghij y z", 5) == ["x", "abcde", "fghij", "y z"]
    assert wrap.wrap("abcdefg h", 4) == ["abcd", "efg", "h"]
    assert wrap.wrap("abcdef gh", 4) == ["abcd", "ef", "gh"]
    assert wrap.wrap("abcdef g", 4) == ["abcd", "ef g"]


def test_part3_no_trailing_space_and_limit():
    text = "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod"
    for w in (7, 12, 20):
        lines = wrap.wrap(text, w)
        assert all(len(l) <= w and l == l.strip() and l for l in lines)
        assert " ".join(lines) == text if w >= 11 else True


# ---- part 4: ini
INI = """\
; top comment
name = demo  ; trailing
# another
debug=true
[db]
host = "localhost ; main"   # quoted
port = 5432 # port
color = #fff
path = a;b
empty =
dup = 1
dup = 2
no equals here
[ spaced ]
k = "unterminated
[empty]
"""


def test_part4_sections():
    got = inicfg.parse_sections(INI)
    assert got == {
        "": {"name": "demo", "debug": "true"},
        "db": {"host": "localhost ; main", "port": "5432", "color": "#fff", "path": "a;b",
               "empty": "", "dup": "2"},
        "spaced": {"k": '"unterminated'},
        "empty": {},
    }
    assert list(got) == ["", "db", "spaced", "empty"]


def test_part4_flat_compat():
    got = inicfg.parse(INI)
    assert got["name"] == "demo" and got["db.host"] == "localhost ; main"
    assert got["db.port"] == "5432" and got["db.color"] == "#fff" and got["db.path"] == "a;b"
    assert got["db.dup"] == "2" and got["spaced.k"] == '"unterminated'
    assert len(got) == 9
    assert inicfg.parse("[a]\nx = 1\n") == {"a.x": "1"}


def test_part4_no_global_section_when_no_keys():
    assert inicfg.parse_sections("[a]\nx=1") == {"a": {"x": "1"}}
    assert inicfg.parse_sections("") == {}
    assert inicfg.parse_sections('k = "a#b" trailing') == {"": {"k": "a#b"}}
    assert inicfg.parse_sections("k = v\t; c") == {"": {"k": "v"}}


# ---- integration (parts 1, 3, 4)
def test_integration():
    text = "[cart]\napple = $1,200.50 ; bulk\npear = (2.25)\nfig = 10\n"
    items = inicfg.parse_sections(text)["cart"]
    total = sum(money.parse_money(v) for v in items.values())
    assert total == 120050 - 225 + 1000
    summary = "Total due is " + money.format_money(total) + " for three fruits."
    assert wrap.wrap(summary, 14) == ["Total due is", "$1,208.25 for", "three fruits."]
