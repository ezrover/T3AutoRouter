import pytest

from graph import closure, dependents, find_cycle, levels
from manifest import CycleError, MissingDependency, load
from plan import plan

DIAMOND = {
    "app": {"deps": ["left", "right"]},
    "left": {"deps": ["base"]},
    "right": {"deps": ["base"]},
    "base": {},
}


def test_diamond_is_not_a_cycle_any_layout():
    assert plan(DIAMOND) == [["base"], ["left", "right"], ["app"]]
    wide = {"top": {"deps": ["a", "b", "c"]}, "a": {"deps": ["z"]}, "b": {"deps": ["z", "a"]}, "c": {"deps": ["z", "b"]}, "z": {}}
    assert plan(wide) == [["z"], ["a"], ["b"], ["c"], ["top"]]


def test_level_is_deepest_need_not_dep_count():
    m = {"app": {"deps": ["core", "lib"]}, "lib": {"deps": ["core"]}, "core": {}, "solo": {}, "tool": {"deps": ["solo"]}}
    assert plan(m) == [["core", "solo"], ["lib", "tool"], ["app"]]
    m2 = {"a": {"deps": ["b", "c", "d"]}, "b": {}, "c": {}, "d": {}}
    assert plan(m2) == [["b", "c", "d"], ["a"]]


def test_load_normalizes_and_validates():
    assert load({"a": {"deps": ["y", "x", "y"], "optional": ["z"]}, "b": {}}) == {"a": (("x", "y"), ("z",)), "b": ((), ())}
    for bad in ([], {"": {}}, {1: {}}, {"a": []}, {"a": {"dep": []}}, {"a": {"deps": "x"}}, {"a": {"deps": [""]}},
                {"a": {"deps": [1]}}, {"a": {"optional": ("x",)}}):
        with pytest.raises(ValueError, match="bad manifest"):
            load(bad)
    with pytest.raises(ValueError, match="bad manifest"):
        plan({"a": {"deps": "x"}})


def test_optional_deps():
    m = {"app": {"deps": ["core"], "optional": ["plugin", "ghost"]}, "core": {}, "plugin": {"deps": ["core"]}}
    assert plan(m, ["app"]) == [["core"], ["app"]]
    assert plan(m, ["app"], enabled=["ghost"]) == [["core"], ["app"]]          # absent from manifest: ignored
    assert plan(m, ["app"], enabled=["plugin"]) == [["core"], ["plugin"], ["app"]]
    assert plan(m, ["app"], enabled={"plugin", "ghost"}) == [["core"], ["plugin"], ["app"]]
    assert plan(m) == [["core"], ["app", "plugin"]]


def test_optional_edge_only_counts_when_enabled_and_for_included_packages():
    m = {"p": {"optional": ["o"]}, "o": {"deps": ["p"]}}
    assert plan(m, ["p"]) == [["p"]]
    assert plan(m, ["o"]) == [["p"], ["o"]]
    with pytest.raises(CycleError) as e:
        plan(m, ["p"], enabled=["o"])
    assert e.value.cycle == ["o", "p", "o"]


def test_optional_not_enabled_is_not_in_edges_or_levels():
    m = {"a": {"optional": ["b"]}, "b": {}}
    assert plan(m, ["a"]) == [["a"]]
    assert plan(m) == [["a", "b"]]
    assert plan(m, enabled=["b"]) == [["b"], ["a"]]


def test_cycle_reporting_is_canonical():
    m = {"app": {"deps": ["c"]}, "a": {"deps": ["b"]}, "b": {"deps": ["c"]}, "c": {"deps": ["a"]}}
    with pytest.raises(CycleError) as e:
        plan(m)
    assert e.value.cycle == ["a", "b", "c", "a"] and str(e.value) == "cycle: a -> b -> c -> a"
    with pytest.raises(CycleError) as e:
        plan(m, ["app"])
    assert e.value.cycle == ["a", "b", "c", "a"]
    with pytest.raises(CycleError) as e:
        plan({"s": {"deps": ["s"]}})
    assert e.value.cycle == ["s", "s"]
    with pytest.raises(CycleError) as e:
        plan({"z": {"deps": ["m"]}, "m": {"deps": ["n"]}, "n": {"deps": ["m"]}, "b": {"deps": ["z"]}})
    assert e.value.cycle == ["m", "n", "m"]
    assert isinstance(e.value, ValueError)


def test_find_cycle_direct():
    assert find_cycle({"a": (), "b": ("a",)}) is None
    assert find_cycle({"a": ("b",), "b": ("a",), "c": ("a",)}) == ["a", "b", "a"]
    assert find_cycle({"x": ("y",), "y": ("z",), "z": ("y",)}) == ["y", "z", "y"]
    assert find_cycle({"p": ("p",)}) == ["p", "p"]
    assert find_cycle({}) is None


def test_cycle_outside_included_set_is_ignored():
    m = {"app": {"deps": ["lib"]}, "lib": {}, "x": {"deps": ["y"]}, "y": {"deps": ["x"]}}
    assert plan(m, ["app"]) == [["lib"], ["app"]]
    with pytest.raises(CycleError):
        plan(m)
    with pytest.raises(CycleError):
        plan(m, ["app", "x"])


def test_missing_required_collects_all():
    m = {"a": {"deps": ["y", "x"]}, "b": {"deps": ["x"]}, "ok": {}, "c": {"deps": ["w"]}}
    with pytest.raises(MissingDependency) as e:
        plan(m, ["a", "b"])
    assert e.value.missing == {"x": ["a", "b"], "y": ["a"]}
    assert str(e.value) == "missing: x (needed by a, b); y (needed by a)"
    assert isinstance(e.value, ValueError)
    assert plan(m, ["ok"]) == [["ok"]]                   # c's problem is outside the closure
    with pytest.raises(MissingDependency) as e:
        plan(m)
    assert e.value.missing == {"w": ["c"], "x": ["a", "b"], "y": ["a"]}
    assert plan({"a": {"optional": ["nope"]}}, enabled=["nope"]) == [["a"]]


def test_missing_reported_before_cycle():
    m = {"a": {"deps": ["b", "gone"]}, "b": {"deps": ["a"]}}
    with pytest.raises(MissingDependency):
        plan(m)


def test_unknown_targets_and_changed():
    with pytest.raises(ValueError, match="unknown package: nope"):
        plan(DIAMOND, ["app", "nope"])
    with pytest.raises(ValueError, match="unknown package: aa"):
        plan(DIAMOND, ["zz", "aa"])
    with pytest.raises(ValueError, match="unknown package: ghost"):
        plan(DIAMOND, changed=["base", "ghost"])
    cyc = {"a": {"deps": ["b"]}, "b": {"deps": ["a"]}}
    with pytest.raises(ValueError, match="unknown package: q"):
        plan(cyc, ["q"])                                  # validated before the cycle is looked for
    with pytest.raises(ValueError, match="unknown package: q"):
        plan(cyc, changed=["q"])
    assert plan(DIAMOND, ("base", "base", "left")) == [["base"], ["left"]]


def test_changed_selects_transitive_dependents_and_relevels():
    m = {"core": {}, "lib": {"deps": ["core"]}, "app": {"deps": ["lib"]}, "cli": {"deps": ["app", "core"]}, "docs": {}}
    assert plan(m) == [["core", "docs"], ["lib"], ["app"], ["cli"]]
    assert plan(m, changed=["lib"]) == [["lib"], ["app"], ["cli"]]
    assert plan(m, changed=["core"]) == [["core"], ["lib"], ["app"], ["cli"]]
    assert plan(m, changed=["cli"]) == [["cli"]]
    assert plan(m, changed=["docs", "app"]) == [["app", "docs"], ["cli"]]
    assert plan(m, changed=[]) == []
    assert plan(m, ["app"], changed=["cli"]) == []                      # cli is not part of this plan
    assert plan(m, ["app"], changed=["core", "cli"]) == [["core"], ["lib"], ["app"]]


def test_changed_follows_enabled_optional_edges_only():
    m = {"a": {"optional": ["b"]}, "b": {}}
    assert plan(m, changed=["b"]) == [["b"]]
    assert plan(m, changed=["b"], enabled=["b"]) == [["b"], ["a"]]


def test_jobs_split_levels():
    m = {f"p{i}": {"deps": ["root"]} for i in range(5)}
    m["root"] = {}
    m["end"] = {"deps": [f"p{i}" for i in range(5)]}
    assert plan(m, jobs=2) == [["root"], ["p0", "p1"], ["p2", "p3"], ["p4"], ["end"]]
    assert plan(m, jobs=5) == [["root"], ["p0", "p1", "p2", "p3", "p4"], ["end"]]
    assert plan(m, jobs=None)[1] == ["p0", "p1", "p2", "p3", "p4"]
    for bad in (0, -1, True, 1.5, "2"):
        with pytest.raises(ValueError, match="jobs"):
            plan(m, jobs=bad)


def test_closure_edges_and_helpers():
    spec = load({"a": {"deps": ["b"], "optional": ["c", "d"]}, "b": {}, "c": {"deps": ["b"]}, "d": {}, "e": {}})
    inc, edges = closure(spec, ["a"], {"c", "zz"})
    assert inc == {"a", "b", "c"} and edges == {"a": ("b", "c"), "b": (), "c": ("b",)}
    assert levels(edges, {"a", "b", "c"}) == [["b"], ["c"], ["a"]]
    assert levels(edges, {"a", "c"}) == [["c"], ["a"]]
    assert levels(edges, {"a"}) == [["a"]]
    assert dependents(edges, ["c"]) == {"c", "a"}
    assert dependents(edges, []) == set()


def test_deep_chain():
    m = {f"n{i:03d}": {"deps": [f"n{i - 1:03d}"] if i else []} for i in range(200)}
    got = plan(m)
    assert len(got) == 200 and got[0] == ["n000"] and got[-1] == ["n199"]
    assert plan(m, changed=["n150"])[0] == ["n150"] and len(plan(m, changed=["n150"])) == 50
