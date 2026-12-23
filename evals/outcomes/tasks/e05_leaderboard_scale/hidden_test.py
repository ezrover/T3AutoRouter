import random
import time
import pytest
from scores import Leaderboard
from ops import run_script
from report import standings


class Oracle:
    def __init__(self):
        self.d = {}


def oracle_rank(d, p):
    return 1 + sum(1 for v in d.values() if v > d[p])


def test_small_randomized_vs_oracle():
    rnd = random.Random(5)
    lb, d = Leaderboard(), {}
    for step in range(3000):
        r = rnd.random()
        p = "p%d" % rnd.randrange(40)
        if r < 0.45:
            s = rnd.randrange(-5, 15)
            lb.set_score(p, s); d[p] = s
        elif r < 0.6:
            if p in d:
                lb.remove(p); del d[p]
            else:
                with pytest.raises(KeyError):
                    lb.remove(p)
        elif r < 0.8:
            if p in d:
                assert lb.rank(p) == oracle_rank(d, p)
                assert lb.score(p) == d[p]
            else:
                with pytest.raises(KeyError):
                    lb.rank(p)
        elif r < 0.9:
            k = rnd.randrange(-1, 50)
            exp = sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:max(k, 0)]
            assert lb.top(k) == exp
        else:
            lo, hi = rnd.randrange(-8, 18), rnd.randrange(-8, 18)
            assert lb.count_between(lo, hi) == sum(1 for v in d.values() if lo <= v <= hi)
        assert len(lb) == len(d)


def test_same_score_update_and_negative_scores():
    lb = Leaderboard()
    lb.set_score("a", -3); lb.set_score("a", -3); lb.set_score("b", -3)
    assert len(lb) == 2 and lb.rank("b") == 1 and lb.count_between(-3, -3) == 2
    lb.set_score("a", 0)
    assert lb.rank("a") == 1 and lb.rank("b") == 2
    assert lb.count_between(-10, -1) == 1


def test_standings_ties():
    lb = Leaderboard()
    for p, s in [("b", 5), ("a", 5), ("c", 4), ("d", 4), ("e", 1)]:
        lb.set_score(p, s)
    assert standings(lb, 4) == ["1. a 5", "1. b 5", "3. c 4", "3. d 4"]
    assert standings(lb, 0) == []


def test_script_errors():
    lb = Leaderboard()
    with pytest.raises(ValueError):
        run_script(lb, ["NOPE 1"])
    with pytest.raises(KeyError):
        run_script(lb, ["RANK ghost"])


def test_large_workload_is_fast():
    rnd = random.Random(11)
    n = 50000
    lines = []
    d = {}
    for i in range(n):
        s = rnd.randrange(0, 20000)
        lines.append("SET u%d %d" % (i, s)); d[i] = s
    names = ["u%d" % i for i in range(n)]
    qpos = []
    for _ in range(50000):
        r = rnd.random()
        i = rnd.randrange(n)
        if r < 0.3:
            lines.append("SET u%d %d" % (i, rnd.randrange(0, 20000)))
        elif r < 0.4:
            lines.append("SET new%d %d" % (_, rnd.randrange(0, 20000)))
        elif r < 0.6:
            lines.append("RANK u%d" % i)
        elif r < 0.8:
            lines.append("TOP %d" % rnd.randrange(1, 20))
        else:
            a = rnd.randrange(0, 20000)
            lines.append("COUNT %d %d" % (a, a + rnd.randrange(0, 3000)))
    lb = Leaderboard()
    t0 = time.perf_counter()
    out = run_script(lb, lines)
    for i in range(0, 200):
        standings(lb, 10)
    elapsed = time.perf_counter() - t0
    assert elapsed < 5.0, elapsed
    # verify a sample against an independent oracle replay
    scores = {}
    qi = 0
    checked = 0
    for line in lines:
        w = line.split()
        if w[0] == "SET":
            scores[w[1]] = int(w[2])
        else:
            res = out[qi]; qi += 1
            if qi % 500 == 0:
                if w[0] == "RANK":
                    assert res == 1 + sum(1 for v in scores.values() if v > scores[w[1]])
                elif w[0] == "TOP":
                    assert res == sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:int(w[1])]
                else:
                    lo, hi = int(w[1]), int(w[2])
                    assert res == sum(1 for v in scores.values() if lo <= v <= hi)
                checked += 1
    assert checked > 20 and qi == len(out)
