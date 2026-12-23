import heapq
import random
import time
import pytest
from graph import BuildGraph, CycleError, UnknownTarget
from affected import affected
from order import build_order
from critical import longest_chain


def timed(fn, limit=2.0):
    t0 = time.perf_counter()
    r = fn()
    assert time.perf_counter() - t0 < limit
    return r


def chain(n):
    g = BuildGraph()
    for i in range(n):
        g.add_target("t%d" % i, ["t%d" % (i - 1)] if i else [])
    return g


def lattice(layers, width):
    g = BuildGraph()
    for l in range(layers):
        for w in range(width):
            deps = ["L%d_%d" % (l - 1, k) for k in range(width)] if l else []
            g.add_target("L%d_%d" % (l, w), deps)
    return g


def test_deep_chain():
    g = chain(20000)
    assert len(timed(lambda: affected(g, ["t0"]))) == 20000
    assert len(timed(lambda: affected(g, ["t19999"]))) == 1
    assert timed(lambda: longest_chain(g, "t19999")) == 20000
    o = timed(lambda: build_order(g, ["t19999"]))
    assert o == ["t%d" % i for i in range(20000)]


def test_lattice():
    g = lattice(60, 5)
    assert timed(lambda: longest_chain(g, "L59_0")) == 60
    assert len(timed(lambda: affected(g, ["L0_3"]))) == 59 * 5 + 1
    o = timed(lambda: build_order(g, ["L59_4"]))
    assert o[:5] == ["L0_%d" % i for i in range(5)] and o[-1] == "L59_4" and len(o) == 59 * 5 + 1


def random_dag(n, seed):
    rnd = random.Random(seed)
    g = BuildGraph()
    names = ["n%05d" % i for i in range(n)]
    rnd.shuffle(names)  # name order unrelated to topological order
    deps = {}
    for i, nm in enumerate(names):
        k = rnd.randrange(0, 4) if i else 0
        deps[nm] = list({names[rnd.randrange(max(0, i - 50), i)] for _ in range(k)}) if i else []
    for nm in rnd.sample(names, len(names)):
        g.add_target(nm, deps[nm])
    return g, deps


def oracle_order(deps, targets):
    need, st = set(), list(targets)
    while st:
        x = st.pop()
        if x in need:
            continue
        need.add(x)
        st.extend(deps[x])
    indeg = {x: len(set(deps[x])) for x in need}
    rev = {x: [] for x in need}
    for x in need:
        for d in set(deps[x]):
            rev[d].append(x)
    h = [x for x in need if indeg[x] == 0]
    heapq.heapify(h)
    out = []
    while h:
        x = heapq.heappop(h)
        out.append(x)
        for y in rev[x]:
            indeg[y] -= 1
            if indeg[y] == 0:
                heapq.heappush(h, y)
    return out


def test_large_random_dag():
    g, deps = random_dag(50000, 1)
    names = sorted(deps)
    tg = [names[100], names[40000], names[777]]
    o = timed(lambda: build_order(g, tg))
    assert o == oracle_order(deps, tg)
    allo = timed(lambda: build_order(g, names))
    assert allo == oracle_order(deps, names)
    rev = {}
    for k, ds in deps.items():
        for d in ds:
            rev.setdefault(d, set()).add(k)
    root = names[5]
    exp, st = {root}, [root]
    while st:
        for y in rev.get(st.pop(), ()):
            if y not in exp:
                exp.add(y); st.append(y)
    assert timed(lambda: affected(g, [root])) == exp
    memo = {}
    for x in allo:
        memo[x] = 1 + max((memo[d] for d in deps[x]), default=0)
    assert timed(lambda: longest_chain(g, allo[-1])) == memo[allo[-1]]


def test_semantics_small():
    g = BuildGraph()
    g.add_target("b", ["a", "a"])
    g.add_target("a")
    g.add_target("c", ["a"])
    assert build_order(g, ["c", "b"]) == ["a", "b", "c"]
    assert affected(g, ["a", "b"]) == {"a", "b", "c"}
    assert build_order(g, []) == []
    g.add_target("c", [])           # redefinition drops the old edge
    assert affected(g, ["a"]) == {"a", "b"}
    assert g.dependents("a") == ["b"]


def test_errors_and_unreached_cycle():
    g = chain(3000)
    g.add_target("x", ["y"])
    g.add_target("y", ["x"])
    g.add_target("w", ["ghost"])
    assert len(build_order(g, ["t2999"])) == 3000
    assert longest_chain(g, "t10") == 11
    assert "x" not in affected(g, ["t0"])
    with pytest.raises(CycleError):
        build_order(g, ["t5", "x"])
    with pytest.raises(CycleError):
        longest_chain(g, "y")
    with pytest.raises(UnknownTarget):
        build_order(g, ["w"])
    with pytest.raises(UnknownTarget):
        build_order(g, ["nonexistent"])
    with pytest.raises(UnknownTarget):
        longest_chain(g, "nonexistent")
    with pytest.raises(UnknownTarget):
        affected(g, ["ghost"])
    # deps of an unreachable cycle must not matter, but a long cycle reached must be detected fast
    g2 = chain(20000)
    g2.add_target("t0", ["t19999"])
    with pytest.raises(CycleError):
        timed(lambda: build_order(g2, ["t19999"]))
    with pytest.raises(CycleError):
        timed(lambda: longest_chain(g2, "t19999"))
