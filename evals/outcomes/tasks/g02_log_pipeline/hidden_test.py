import pytest

import logparse
import redact
import topk
import window


# ---- part 1: parse_line
@pytest.mark.parametrize("line,want", [
    ("1970-01-01 00:00:00 INFO start", (0, "INFO", "start")),
    ("2024-03-05 10:15:30 [warning] disk  almost   full  ", (1709633730, "WARN", "disk  almost   full")),
    ("  2000-02-29 23:59:59   ERR   boom: x=1", (951868799, "ERROR", "boom: x=1")),
    ("2024-03-05 10:15:30 DEBUG", (1709633730, "DEBUG", "")),
    ("2024-03-05 10:15:30 [error]", (1709633730, "ERROR", "")),
    ("1969-12-31 23:59:59 info before", (-1, "INFO", "before")),
    ("2038-01-19 03:14:08 Info y2038", (2147483648, "INFO", "y2038")),
    ("2024-03-05 10:15:30 warn\ttabbed", (1709633730, "WARN", "tabbed")),
])
def test_part1_valid(line, want):
    assert logparse.parse_line(line) == want


@pytest.mark.parametrize("line", [
    "", "hello", "2024-13-05 10:15:30 INFO x", "2023-02-29 10:15:30 INFO x", "2024-03-05 24:00:00 INFO x",
    "2024-03-05 10:15:60 INFO x", "0000-01-01 00:00:00 INFO x", "2024-03-05 10:15:30 FATAL x",
    "2024-03-05 10:15:30 [INFO x", "2024-03-05 10:15:30 INFO] x", "2024-03-05  10:15:30 INFO x",
    "2024-3-5 10:15:30 INFO x", "2024-03-05T10:15:30 INFO x", "2024-03-05 10:15:30 INFOx y",
    "2024-03-05 10:15:30 [[INFO]] x", "٢024-03-05 10:15:30 INFO x", "2024-03-05 10:15:30 123 x",
])
def test_part1_invalid(line):
    assert logparse.parse_line(line) is None


# ---- part 2: windows
def test_part2_aligned_and_filled():
    assert window.tumbling([125, 61, 3, 130], 60) == [(0, 1), (60, 1), (120, 2)]
    assert window.tumbling([5, 95], 30) == [(0, 1), (30, 0), (60, 0), (90, 1)]
    assert window.tumbling([7], 5) == [(5, 1)]


def test_part2_edges():
    assert window.tumbling([], 10) == []
    assert window.tumbling([-1, 0, 9, 10], 10) == [(-10, 1), (0, 2), (10, 1)]
    assert window.tumbling([-25], 10) == [(-30, 1)]
    assert window.tumbling([3, 3, 3], 1) == [(3, 3)]
    assert window.tumbling([60], 60) == [(60, 1)]
    with pytest.raises(ValueError):
        window.tumbling([1], 0)
    with pytest.raises(ValueError):
        window.tumbling([], -5)


def test_part2_large_gap_is_correct():
    out = window.tumbling([0, 10_000], 10)
    assert len(out) == 1001 and out[0] == (0, 1) and out[-1] == (10000, 1)
    assert sum(c for _, c in out) == 2 and out[500] == (5000, 0)


def test_part2_busiest():
    assert window.busiest([]) is None
    assert window.busiest([(0, 2), (10, 5), (20, 5), (30, 1)]) == (10, 5)
    assert window.busiest([(30, 5), (10, 5), (20, 5)]) == (10, 5)
    assert window.busiest([(0, 0)]) == (0, 0)
    assert window.busiest([(0, 1), (10, 2)]) == (10, 2)


# ---- part 3: redact
@pytest.mark.parametrize("text,want", [
    ("password=abc, user=bob", "password=***, user=bob"),
    ("Token: s3cr3t;next", "Token: ***;next"),
    ("API_KEY = k-123 end", "API_KEY = *** end"),
    ("access_token=x mytoken=y", "access_token=x mytoken=y"),
    ("secret:  hush", "secret:  ***"),
    ("passwd=a@example.com", "passwd=***"),
    ("mail alice.o+tag@example.com now", "mail <email> now"),
    ("contact a@example.com.", "contact <email>."),
    ("user@localhost", "user@localhost"),
    ("from 203.0.113.1:8080 to 198.51.100.255", "from <ip>:8080 to <ip>"),
    ("v1.2.3.4.5 and 256.1.1.1 and 11.22.33.444", "v1.2.3.4.5 and 256.1.1.1 and 11.22.33.444"),
    ("ip=0.0.0.0, 255.255.255.255.", "ip=<ip>, <ip>."),
    ("nothing here 12.5", "nothing here 12.5"),
    ("1.2.3.4", "<ip>"),
    ("(1.2.3.4)", "(<ip>)"),
    ("password=x 8.8.8.8 me@example.com", "password=*** <ip> <email>"),
    ("ver 1.02.003.4", "ver <ip>"),
])
def test_part3_redact(text, want):
    assert redact.redact(text) == want


# ---- part 4: words
def test_part4_top_words_ties_and_quotes():
    lines = ["The cat and the dog", "'cat' dog's DOG", "it is a bird, a BIRD"]
    assert topk.top_words(lines, 10) == [("bird", 2), ("cat", 2), ("dog", 2), ("dog's", 1)]
    assert topk.top_words(lines, 2) == [("bird", 2), ("cat", 2)]
    assert topk.top_words(["x y z"], 0) == []
    assert topk.top_words(["x y z"], -3) == []
    assert topk.top_words(["''' ' don't"], 5) == [("don't", 1)]


def test_part4_counter():
    wc = topk.WordCounter()
    wc.add("b b x")
    wc.add_many(iter(["x c the", "zz"]))
    assert wc.total == 6
    assert wc.top(3) == [("b", 2), ("x", 2), ("c", 1)]
    assert wc.top(99) == [("b", 2), ("x", 2), ("c", 1), ("zz", 1)]
    wc.add("zz zz zz")
    assert wc.top(1) == [("zz", 4)] and wc.total == 9


def test_part4_custom_stopwords_replace_defaults():
    wc = topk.WordCounter(stopwords=["Foo", "bar"])
    wc.add("foo bar the BAR Baz")
    assert wc.top(5) == [("baz", 1), ("the", 1)]
    assert wc.total == 2
    assert topk.WordCounter(stopwords=[]).top(1) == []


def test_part4_counters_independent():
    a, b = topk.WordCounter(), topk.WordCounter()
    a.add("x x")
    assert b.top(5) == [] and b.total == 0
    assert topk.top_words(["x"], 5) == [("x", 1)]


# ---- integration (parts 1, 2, 3, 4)
def test_integration():
    raw = [
        "2024-01-01 00:00:05 INFO ok from 203.0.113.1",
        "2024-01-01 00:00:59 ERROR login failed for amy@example.com password=hunter2",
        "2024-01-01 00:03:10 [warn] retry login for amy@example.com",
        "garbage line",
        "2024-01-01 00:03:11 ERR login failed for bob@example.com",
    ]
    parsed = [p for p in map(logparse.parse_line, raw) if p]
    bad = [p for p in parsed if p[1] in ("WARN", "ERROR")]
    wins = window.tumbling([p[0] for p in bad], 60)
    base = 1704067200
    assert wins == [(base, 1), (base + 60, 0), (base + 120, 0), (base + 180, 2)]
    assert window.busiest(wins) == (base + 180, 2)
    wc = topk.WordCounter()
    wc.add_many(redact.redact(p[2]) for p in bad)
    assert wc.top(4) == [("email", 3), ("for", 3), ("login", 3), ("failed", 2)]
