import pytest
from constraint import Constraint
from index import Index
from resolver import NoMatch, best_match, resolve
from version import Version


def test_order():
    assert Version("1.2.3") < Version("1.10.0")
    assert Version("1.0.0-alpha") < Version("1.0.0")
    assert Version("1.0.0-alpha") < Version("1.0.0-beta")


def test_caret_tilde():
    assert Constraint("^1.2.3").matches(Version("1.9.0"))
    assert not Constraint("^1.2.3").matches(Version("2.0.0"))
    assert Constraint("~1.2.3").matches(Version("1.2.9"))
    assert not Constraint("~1.2.3").matches(Version("1.3.0"))


def test_resolve():
    ix = Index()
    for v in ["1.0.0", "1.2.0", "2.0.0"]:
        ix.add("a", v)
    assert resolve(ix, [("a", "^1.0.0")]) == {"a": "1.2.0"}
    with pytest.raises(NoMatch):
        resolve(ix, [("zz", "*")])
    assert best_match(["1.0.0"], ">=2.0.0") is None
