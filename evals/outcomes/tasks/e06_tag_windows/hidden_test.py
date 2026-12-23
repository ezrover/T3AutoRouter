import random
import time
import pytest
from logparse import parse_lines, Event
from windows import shortest_window
from report import tightest_by_service


def brute(events, need):
    need = set(need)
    best = None
    for i in range(len(events)):
        for j in range(i, len(events)):
            if need <= {e.tag for e in events[i:j + 1]}:
                span = events[j].ts - events[i].ts
                if best is None or span < best[0]:
                    best = (span, i, j)
    return None if best is None else (best[1], best[2])


def test_window_vs_brute_force():
    rnd = random.Random(3)
    for _ in range(400):
        n = rnd.randrange(0, 25)
        ts = sorted(rnd.randrange(0, 15) for _ in range(n))
        evs = [Event(t, "s", rnd.choice("abcd")) for t in ts]
        need = rnd.sample("abcd", rnd.randrange(1, 4))
        assert shortest_window(evs, need) == brute(evs, need), (evs, need)


def test_tie_and_equal_timestamps():
    evs = [Event(0, "s", "a"), Event(2, "s", "b"), Event(5, "s", "a"), Event(7, "s", "b")]
    assert shortest_window(evs, "ab") == (0, 1)
    evs = [Event(0, "s", "x"), Event(0, "s", "a"), Event(5, "s", "b")]
    assert shortest_window(evs, "ab") == (0, 2)
    assert shortest_window(evs, ["a"]) == (0, 1)
    assert shortest_window([], ["a"]) is None


def test_parse_variants_and_errors():
    ev = parse_lines(["  3 api  t1   hello world  ", "\t", "# 4 x y", "3 b t2"])
    assert ev == [Event(3, "api", "t1"), Event(3, "b", "t2")]
    with pytest.raises(ValueError, match="line 3"):
        parse_lines(["1 a b", "# ok", "1.5 a b"])
    with pytest.raises(ValueError, match="line 2"):
        parse_lines(["1 a b", "   2 a  "])


def test_report_small():
    lines = ["1 b a", "2 c a", "3 b b", "4 c b", "5 c a", "6 c b", "# x", "7 b a"]
    r = tightest_by_service(lines, ["a", "b"])
    assert list(r) == ["b", "c"] and r == {"b": (1, 3), "c": (4, 5)}
    assert tightest_by_service(lines, ["a", "zz"]) == {}
    with pytest.raises(ValueError):
        tightest_by_service(lines, [])


def test_large_run_is_fast():
    rnd = random.Random(8)
    tags = ["t%d" % i for i in range(30)]
    lines = []
    ts = 0
    for i in range(200000):
        ts += rnd.randrange(0, 3)
        lines.append("%d svc%04d %s msg number %d" % (ts, rnd.randrange(2000), rnd.choice(tags), i))
    required = ["t1", "t2", "t3", "t4", "t5"]
    t0 = time.perf_counter()
    res = tightest_by_service(lines, required)
    elapsed = time.perf_counter() - t0
    assert elapsed < 3.0, elapsed
    assert list(res) == sorted(res) and len(res) > 500
    for svc in ["svc0007", "svc1234", "svc1999"]:
        evs = [e for e in parse_lines(lines) if e.service == svc]
        w = brute(evs, required) if len(evs) < 150 else None
        if w:
            assert res[svc] == (evs[w[0]].ts, evs[w[1]].ts)
    # one whole-stream check with a missing tag: no window, must not be quadratic
    t0 = time.perf_counter()
    big = parse_lines(lines)
    assert shortest_window(big, ["t1", "absent"]) is None
    assert time.perf_counter() - t0 < 3.0
