import pytest
from errors import CycleError, UndefinedCell
from sheet import Sheet


class Counter:
    def __init__(self, fn):
        self.fn, self.n = fn, 0

    def __call__(self, *a):
        self.n += 1
        return self.fn(*a)


def chain():
    s = Sheet()
    s.set("a", 1)
    fb, fc, fd = Counter(lambda a: a + 1), Counter(lambda b: b * 2), Counter(lambda c: c + 100)
    s.define("b", ["a"], fb)
    s.define("c", ["b"], fc)
    s.define("d", ["c"], fd)
    return s, fb, fc, fd


def test_transitive_invalidation():
    s, fb, fc, fd = chain()
    assert s.get("d") == 104
    s.set("a", 5)
    assert s.get("d") == 112
    assert (fb.n, fc.n, fd.n) == (2, 2, 2)


def test_lazy_and_cached():
    s, fb, fc, fd = chain()
    assert (fb.n, fc.n, fd.n) == (0, 0, 0)
    s.get("b")
    assert (fb.n, fc.n, fd.n) == (1, 0, 0)
    s.get("d"); s.get("d"); s.get("c")
    assert (fb.n, fc.n, fd.n) == (1, 1, 1)


def test_diamond_computed_once():
    s = Sheet()
    s.set("a", 1)
    top = Counter(lambda x, y: x + y)
    s.define("l", ["a"], lambda a: a + 1)
    s.define("r", ["a"], lambda a: a * 3)
    s.define("t", ["l", "r"], top)
    assert s.get("t") == 5
    s.set("a", 2)
    assert s.get("t") == 9
    assert top.n == 2
    s.get("t")
    assert top.n == 2


def test_set_same_value_is_noop():
    s, fb, fc, fd = chain()
    s.get("d")
    s.set("a", 1)
    s.get("d")
    assert (fb.n, fc.n, fd.n) == (1, 1, 1)


def test_redefine_drops_old_dependencies():
    s = Sheet()
    s.set("x", 1)
    s.set("y", 10)
    f = Counter(lambda v: v)
    s.define("z", ["x"], f)
    assert s.get("z") == 1
    s.define("z", ["y"], f)
    assert s.get("z") == 10
    assert f.n == 2
    s.set("x", 99)
    assert s.get("z") == 10
    assert f.n == 2          # z no longer reads x
    s.set("y", 11)
    assert s.get("z") == 11 and f.n == 3


def test_redefine_as_constant_drops_dependencies_and_invalidates_readers():
    s = Sheet()
    s.set("x", 1)
    f = Counter(lambda v: v)
    s.define("z", ["x"], f)
    s.define("w", ["z"], lambda z: z + 1)
    assert s.get("w") == 2
    s.set("z", 50)
    assert s.get("w") == 51
    s.set("x", 7)
    s.get("w")
    assert f.n == 1


def test_cycle_rejected_new_cell_leaves_no_trace():
    s = Sheet()
    s.define("a", ["b"], lambda b: b)
    with pytest.raises(CycleError):
        s.define("b", ["a"], lambda a: a)
    with pytest.raises(UndefinedCell) as e:
        s.get("a")
    assert e.value.args == ("b",)
    s.set("b", 4)
    assert s.get("a") == 4
    s.set("b", 5)
    assert s.get("a") == 5


def test_cycle_rejected_keeps_previous_definition_and_cache():
    s = Sheet()
    s.set("p", 3)
    s.set("q", 4)
    f = Counter(lambda p: p + 1)
    s.define("m", ["p"], f)
    s.define("n", ["m"], lambda m: m * 2)
    assert s.get("n") == 8
    with pytest.raises(CycleError):
        s.define("m", ["n"], lambda n: n)
    assert s.get("n") == 8 and f.n == 1      # nothing was invalidated or recomputed
    s.set("p", 10)
    assert s.get("n") == 22                  # m still reads p
    s.set("q", 0)
    assert s.get("n") == 22 and f.n == 2


def test_self_cycle():
    s = Sheet()
    s.set("a", 1)
    with pytest.raises(CycleError):
        s.define("a", ["a"], lambda a: a)
    assert s.get("a") == 1


def test_remove_and_recreate():
    s = Sheet()
    s.set("a", 1)
    s.define("b", ["a"], lambda a: a + 1)
    s.define("c", ["b"], lambda b: b + 1)
    assert s.get("c") == 3
    s.remove("b")
    with pytest.raises(UndefinedCell) as e:
        s.get("c")
    assert e.value.args == ("b",)
    s.define("b", ["a"], lambda a: a + 100)
    assert s.get("c") == 102
    s.set("a", 2)
    assert s.get("c") == 103


def test_remove_constant_then_set_again():
    s = Sheet()
    s.set("a", 1)
    s.define("b", ["a"], lambda a: a)
    s.get("b")
    s.remove("a")
    with pytest.raises(UndefinedCell):
        s.get("b")
    s.set("a", 9)
    assert s.get("b") == 9
    s.remove("nothing")


def test_failing_formula_not_cached():
    s = Sheet()
    s.set("a", 0)
    calls = []

    def f(a):
        calls.append(a)
        return 10 // a

    s.define("b", ["a"], f)
    with pytest.raises(ZeroDivisionError):
        s.get("b")
    with pytest.raises(ZeroDivisionError):
        s.get("b")
    assert len(calls) == 2
    s.set("a", 5)
    assert s.get("b") == 2


def test_dependency_order_preserved():
    s = Sheet()
    s.set("a", "A")
    s.set("b", "B")
    s.define("c", ["b", "a", "b"], lambda *v: "".join(v))
    assert s.get("c") == "BAB"
    s.set("a", "x")
    assert s.get("c") == "BxB"
