import pytest
from constraint import Constraint
from index import Index
from resolver import NoMatch, best_match, resolve
from version import Version


def V(t):
    return Version(t)


@pytest.mark.parametrize("lo,hi", [
    ("1.0.0-alpha", "1.0.0-alpha.1"), ("1.0.0-alpha.1", "1.0.0-alpha.beta"),
    ("1.0.0-alpha.beta", "1.0.0-beta"), ("1.0.0-beta", "1.0.0-beta.2"),
    ("1.0.0-beta.2", "1.0.0-beta.11"), ("1.0.0-beta.11", "1.0.0-rc.1"),
    ("1.0.0-rc.1", "1.0.0"), ("1.0.0-rc.2", "1.0.0-rc.10"), ("1.9.0", "1.10.0"),
    ("1.0.0-9", "1.0.0-10"), ("1.0.0-99", "1.0.0-a"), ("1.0.0-B", "1.0.0-a"),
    ("2.0.0-0", "2.0.0"), ("0.9.99", "1.0.0-0"),
])
def test_ordering(lo, hi):
    assert V(lo) < V(hi) and V(hi) > V(lo) and V(lo) <= V(hi) and V(hi) >= V(lo)
    assert not V(hi) < V(lo)


def test_equality_ignores_build():
    assert V("1.0.0+a") == V("1.0.0+b") == V("1.0.0")
    assert hash(V("1.0.0+a")) == hash(V("1.0.0"))
    assert V("1.0.0-rc.1+x") == V("1.0.0-rc.1")
    assert V("1.0.0-rc.1") != V("1.0.0")
    assert V("1.0.0+a") <= V("1.0.0+b") and V("1.0.0+a") >= V("1.0.0+b")
    assert not V("1.0.0+a") < V("1.0.0+b")


@pytest.mark.parametrize("bad", ["1.0", "01.0.0", "1.0.0-", "1.0.0-01", "1.0.0-a..b", "v1.0.0",
                                 "1.0.0+", "1.0.0-a_b", "1.0.0 ", "1.0.x", ""])
def test_bad_versions(bad):
    with pytest.raises(ValueError):
        Version(bad)


def test_good_versions():
    for ok in ["0.0.0", "1.0.0-0", "1.0.0-0a", "1.0.0-a-b.c", "1.0.0+001", "1.0.0-x+y.z"]:
        V(ok)


@pytest.mark.parametrize("c,v,want", [
    ("^1.2.3", "1.2.3", True), ("^1.2.3", "1.99.0", True), ("^1.2.3", "2.0.0", False), ("^1.2.3", "1.2.2", False),
    ("^0.2.3", "0.2.9", True), ("^0.2.3", "0.3.0", False), ("^0.2.3", "0.5.0", False),
    ("^0.0.3", "0.0.3", True), ("^0.0.3", "0.0.4", False), ("^0.0.3", "0.1.0", False),
    ("~1.2.3", "1.2.99", True), ("~1.2.3", "1.3.0", False), ("~0.2.0", "0.2.5", True),
    ("<=1.4.0", "1.4.0", True), ("<=1.4.0", "1.4.1", False), (">=1.4.0", "1.4.0", True),
    (">1.4.0", "1.4.0", False), ("<1.4.0", "1.3.9", True), ("!=1.4.0", "1.4.0", False), ("!=1.4.0", "1.4.1", True),
    ("=1.4.0", "1.4.0", True), ("==1.4.0", "1.4.0", True), ("1.4.0", "1.4.0", True), ("1.4.0", "1.4.1", False),
    ("1.4.0", "1.4.0+build", True),
    (">= 1.0.0 , < 2.0.0", "1.5.0", True), (">= 1.0.0 , < 2.0.0", "2.0.0", False),
    ("*", "9.9.9", True), (">=1.0.0, !=1.2.0", "1.2.0", False), (">=1.0.0, !=1.2.0", "1.3.0", True),
])
def test_matches(c, v, want):
    assert Constraint(c).matches(V(v)) is want


@pytest.mark.parametrize("c,v,want", [
    ("^1.2.3", "1.3.0-beta.1", False), ("*", "1.0.0-rc.1", False), (">=1.0.0", "2.0.0-rc.1", False),
    ("<2.0.0", "2.0.0-rc.1", False), ("<2.0.0", "1.9.0-rc.1", False),
    (">=1.0.0-alpha", "1.0.0-beta.2", True), (">=1.0.0-alpha", "1.1.0-alpha", False),
    (">=1.0.0-alpha", "1.0.0", True), (">=1.0.0-alpha", "1.0.0-0", False),
    ("^1.2.3-beta.1", "1.2.3-beta.2", True), ("^1.2.3-beta.1", "1.2.3-beta.0", False),
    ("^1.2.3-beta.1", "1.3.0-beta.1", False), ("^1.2.3-beta.1", "1.4.0", True),
    ("=1.0.0-rc.1", "1.0.0-rc.1", True), ("!=1.0.0-rc.1", "1.0.0-rc.2", True),
    (">=1.0.0-rc.1, <1.0.0", "1.0.0-rc.5", True), (">=1.0.0-rc.1, <1.0.0", "1.0.0", False),
    ("~1.2.3-rc.1", "1.2.3-rc.9", True), ("~1.2.3-rc.1", "1.2.4-rc.9", False),
])
def test_prerelease_rule(c, v, want):
    assert Constraint(c).matches(V(v)) is want


@pytest.mark.parametrize("bad", ["", "   ", ">=", "^1.2", "~1", "1.0", ">=1.0.0,", ",>=1.0.0", "foo", ">>1.0.0",
                                 "^ 1.0.0 2.0.0", "^01.0.0"])
def test_bad_constraints(bad):
    with pytest.raises(ValueError):
        Constraint(bad)


def test_best_match():
    vs = ["1.0.0-rc.2", "1.0.0-rc.10", "0.9.0"]
    assert best_match(vs, ">=1.0.0-rc.1") == "1.0.0-rc.10"
    assert best_match(vs, "*") == "0.9.0"
    assert best_match(["1.2.0", "1.3.0-beta.1"], "^1.2.0") == "1.2.0"
    assert best_match(["1.2.0", "1.10.0", "1.9.0"], "^1.0.0") == "1.10.0"
    assert best_match([], "*") is None
    assert best_match(["0.5.0", "0.2.9"], "^0.2.3") == "0.2.9"


def make_index():
    ix = Index()
    for v in ["1.0.0", "1.2.0", "1.4.0", "1.6.0", "2.0.0"]:
        ix.add("a", v)
    ix.add("a", "1.5.0", yanked=True)
    ix.add("b", "1.0.0")
    ix.add("b", "1.1.0", yanked=True)
    ix.add("only-yanked", "1.0.0", yanked=True)
    return ix


def test_resolve_skips_yanked_and_combines():
    ix = make_index()
    assert resolve(ix, [("a", ">=1.0.0"), ("b", "*"), ("a", "<1.6.0")]) == {"a": "1.4.0", "b": "1.0.0"}
    assert list(resolve(ix, [("b", "*"), ("a", "^1.0.0")])) == ["b", "a"]
    assert resolve(ix, [("a", "<=1.5.0")]) == {"a": "1.4.0"}
    assert resolve(ix, [("b", "^1.0.0")]) == {"b": "1.0.0"}


def test_resolve_nomatch():
    ix = make_index()
    for reqs, name in [([("only-yanked", "*")], "only-yanked"), ([("nope", "*")], "nope"),
                       ([("a", ">=2.0.0"), ("a", "<2.0.0")], "a"), ([("b", "^1.0.0"), ("a", ">=3.0.0")], "a")]:
        with pytest.raises(NoMatch) as e:
            resolve(ix, reqs)
        assert e.value.args == (name,) or str(name) in str(e.value)
