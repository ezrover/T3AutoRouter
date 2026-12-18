import pytest
from graph import BuildGraph, CycleError, UnknownTarget
from affected import affected
from order import build_order
from critical import longest_chain


def make():
    g = BuildGraph()
    g.add_target("app", ["lib", "util"])
    g.add_target("lib", ["util", "core"])
    g.add_target("util", ["core"])
    g.add_target("core")
    g.add_target("docs", ["app"])
    return g


def test_affected():
    g = make()
    assert affected(g, ["util"]) == {"util", "lib", "app", "docs"}
    assert affected(g, []) == set()
    with pytest.raises(UnknownTarget):
        affected(g, ["nope"])


def test_order_ties_and_closure():
    g = make()
    assert build_order(g, ["app"]) == ["core", "util", "lib", "app"]
    assert build_order(g, ["util", "lib"]) == ["core", "util", "lib"]


def test_unknown_and_cycle():
    g = BuildGraph()
    g.add_target("a", ["b"])
    g.add_target("b", ["a"])
    g.add_target("c", ["zzz"])
    g.add_target("ok")
    with pytest.raises(CycleError):
        build_order(g, ["a"])
    with pytest.raises(UnknownTarget):
        build_order(g, ["c"])
    assert build_order(g, ["ok"]) == ["ok"]


def test_longest_chain():
    g = make()
    assert longest_chain(g, "docs") == 5
    assert longest_chain(g, "core") == 1
    g.add_target("core", ["docs"])
    with pytest.raises(CycleError):
        longest_chain(g, "app")
