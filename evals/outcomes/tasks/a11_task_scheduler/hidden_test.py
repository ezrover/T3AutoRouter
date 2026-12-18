import copy
import pytest
from scheduler import schedule, makespan, critical_path

def T(d, deps=(), p=0):
    return {"duration": d, "deps": list(deps), "priority": p}

def test_single_worker_priority_then_name():
    tasks = {"b": T(2), "a": T(3), "c": T(1, p=5)}
    r = schedule(tasks, 1)
    assert r == {"c": (0, 1, 0), "a": (1, 4, 0), "b": (4, 6, 0)}
    assert makespan(r) == 6

def test_two_workers_lowest_idle_worker():
    tasks = {"a": T(4), "b": T(2), "c": T(2), "d": T(1)}
    r = schedule(tasks, 2)
    # t0: a->w0, b->w1 ; t2: b ends, c->w1 ; t4: a ends (w0), c ends (w1): d -> w0
    assert r == {"a": (0, 4, 0), "b": (0, 2, 1), "c": (2, 4, 1), "d": (4, 5, 0)}

def test_dependencies_block_until_end():
    tasks = {"a": T(3), "b": T(1, ["a"]), "c": T(5), "d": T(2, ["b", "c"])}
    r = schedule(tasks, 2)
    assert r["a"] == (0, 3, 0)
    assert r["c"] == (0, 5, 1)
    assert r["b"] == (3, 4, 0)
    assert r["d"] == (5, 7, 0)
    assert makespan(r) == 7

def test_idle_worker_tie_when_both_free():
    tasks = {"x": T(2), "y": T(2), "z": T(1, ["x", "y"])}
    r = schedule(tasks, 3)
    assert r["x"] == (0, 2, 0) and r["y"] == (0, 2, 1)
    assert r["z"] == (2, 3, 0)

def test_priority_among_ready_after_completion():
    tasks = {"root": T(1), "lo": T(2, ["root"], 1), "hi": T(2, ["root"], 9), "mid": T(2, ["root"], 5)}
    r = schedule(tasks, 2)
    assert r["hi"] == (1, 3, 0) and r["mid"] == (1, 3, 1)
    assert r["lo"] == (3, 5, 0)

def test_more_workers_than_tasks():
    r = schedule({"a": T(1), "b": T(1)}, 10)
    assert r == {"a": (0, 1, 0), "b": (0, 1, 1)}

def test_start_equals_dep_end_exactly():
    r = schedule({"a": T(2), "b": T(2, ["a"])}, 2)
    assert r["b"] == (2, 4, 0)

def test_default_keys_optional():
    r = schedule({"a": {"duration": 2}, "b": {"duration": 1, "deps": ["a"]}}, 1)
    assert r == {"a": (0, 2, 0), "b": (2, 3, 0)}

def test_empty():
    assert schedule({}, 3) == {}
    assert makespan({}) == 0
    assert critical_path({}) == (0, [])

def test_input_not_modified():
    tasks = {"a": T(2), "b": T(1, ["a"])}
    snap = copy.deepcopy(tasks)
    schedule(tasks, 1); critical_path(tasks)
    assert tasks == snap

def test_critical_path_basic():
    tasks = {"a": T(2), "b": T(3, ["a"]), "c": T(1, ["a"]), "d": T(2, ["b", "c"])}
    assert critical_path(tasks) == (7, ["a", "b", "d"])

def test_critical_path_tie_lexicographic():
    tasks = {"s": T(1), "x": T(2, ["s"]), "y": T(2, ["s"]), "e": T(1, ["x", "y"])}
    assert critical_path(tasks) == (4, ["s", "x", "e"])
    # tie between disjoint chains: compare whole lists
    tasks = {"q": T(3), "b": T(1), "c": T(2, ["b"])}
    assert critical_path(tasks) == (3, ["b", "c"])

def test_critical_path_single_longest_not_most_nodes():
    tasks = {"a": T(1), "b": T(1, ["a"]), "c": T(1, ["b"]), "z": T(10)}
    assert critical_path(tasks) == (10, ["z"])

@pytest.mark.parametrize("fn", ["schedule", "critical_path"])
def test_errors(fn):
    import scheduler
    f = getattr(scheduler, fn)
    args = (1,) if fn == "schedule" else ()
    for bad in [
        {"a": T(1, ["nope"])},
        {"a": T(1, ["a"])},
        {"a": T(1, ["b"]), "b": T(1, ["c"]), "c": T(1, ["a"])},
        {"a": T(0)},
        {"a": T(-2)},
        {"a": {"duration": 1.5}},
        {"a": {"duration": True}},
        {"a": T(1), "b": T(1, ["c"]), "c": T(1, ["b"])},
    ]:
        with pytest.raises(ValueError):
            f(bad, *args)

def test_bad_workers():
    with pytest.raises(ValueError):
        schedule({"a": T(1)}, 0)
    with pytest.raises(ValueError):
        schedule({}, -1)

def test_larger_deterministic():
    tasks = {}
    for i in range(12):
        tasks["t%02d" % i] = T(1 + (i * 7) % 4, ["t%02d" % j for j in range(i) if (i + j) % 5 == 0], i % 3)
    r = schedule(tasks, 3)
    # invariants: deps respected, no worker overlap, each duration exact
    for n, (s, e, w) in r.items():
        assert e - s == tasks[n]["duration"]
        for d in tasks[n]["deps"]:
            assert r[d][1] <= s
    for w in range(3):
        iv = sorted((s, e) for (s, e, ww) in r.values() if ww == w)
        for (s1, e1), (s2, e2) in zip(iv, iv[1:]):
            assert e1 <= s2
