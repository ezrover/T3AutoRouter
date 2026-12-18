import pytest

from audit import Audit
from engine import Engine
from matcher import match, normalize, specificity
from roles import RoleSet


@pytest.mark.parametrize("pat,path,want", [
    ("docs/*", "docs/a", True), ("docs/*", "docs/a/b", False), ("docs/*", "docs", False),
    ("docs/**", "docs", True), ("docs/**", "docs/a/b/c", True), ("docs/**", "doc", False),
    ("**", "", True), ("**", "a/b", True), ("**/x", "x", True), ("**/x", "a/b/x", True),
    ("a/**/z", "a/z", True), ("a/**/z", "a/b/c/z", True), ("a/**/z", "a/b/c", False),
    ("a*b", "a/b", False), ("a*b", "axxb", True), ("a**b", "a/b", False), ("a**b", "axb", True),
    ("f?le", "file", True), ("f?le", "fle", False), ("f?le", "f/le", False),
    ("Docs/*", "docs/a", False), ("/a//b/", "a/./b", True), ("*.txt", "notes.txt", True),
    ("*.txt", "a/notes.txt", False), ("a/*/c", "a/b/c", True), ("a/*/c", "a/c", False),
    ("*", "", False),
])
def test_match(pat, path, want):
    assert match(pat, path) is want


def test_normalize_and_dotdot():
    assert normalize("/a//b/./") == "a/b"
    with pytest.raises(ValueError):
        normalize("a/../b")
    with pytest.raises(ValueError):
        match("a/*", "a/../b")


def test_specificity_order():
    assert specificity("docs/secret/**") == (2, 10, -1)
    assert specificity("docs/*") == (1, 4, 0)
    assert specificity("**") == (0, 0, -1)
    assert specificity("docs/secret/**") > specificity("docs/**")
    assert specificity("docs/a/b") > specificity("docs/a/*")
    assert specificity("docs/abc*") < specificity("docs/abcd")
    assert specificity("a/*") > specificity("a/**")      # same literals, fewer '**'


def test_roles_validation():
    with pytest.raises(ValueError, match="unknown role: ghost"):
        RoleSet({"a": {"inherits": ["ghost"]}})
    with pytest.raises(ValueError, match="role cycle: a -> b -> a"):
        RoleSet({"a": {"inherits": ["b"]}, "b": {"inherits": ["a"]}})
    with pytest.raises(ValueError, match="role cycle: b -> c -> b"):
        RoleSet({"a": {"inherits": ["b"]}, "b": {"inherits": ["c"]}, "c": {"inherits": ["b"]}})
    with pytest.raises(ValueError, match="role cycle: x -> x"):
        RoleSet({"x": {"inherits": ["x"]}})
    with pytest.raises(ValueError, match="bad effect: permit"):
        RoleSet({"a": {"rules": [("permit", "x", "y")]}})


def test_cycle_in_unused_role_rejected_on_construction():
    with pytest.raises(ValueError):
        RoleSet({"ok": {}, "p": {"inherits": ["q"]}, "q": {"inherits": ["p"]}})


def test_diamond_is_not_a_cycle_and_rules_not_duplicated():
    rs = RoleSet({
        "base": {"rules": [("allow", "r", "base/**")]},
        "left": {"inherits": ["base"], "rules": [("allow", "r", "left")]},
        "right": {"inherits": ["base"], "rules": [("deny", "r", "right")]},
        "top": {"inherits": ["left", "right"], "rules": [("allow", "r", "top")]},
    })
    assert rs.rules_for("top") == [
        ("allow", "r", "top"), ("allow", "r", "left"), ("allow", "r", "base/**"), ("deny", "r", "right")]
    assert rs.rules_for("base") == [("allow", "r", "base/**")]
    with pytest.raises(ValueError, match="unknown role: nope"):
        rs.rules_for("nope")


def test_audit_bounded_and_copy():
    a = Audit(limit=3)
    for i in range(5):
        a.record("u", "act", f"r{i}", i % 2 == 0)
    got = a.entries()
    assert [e[2] for e in got] == ["r2", "r3", "r4"]
    got.clear()
    assert len(a.entries()) == 3
    assert a.entries()[0] == ("u", "act", "r2", True)


ROLES = RoleSet({
    "viewer": {"rules": [("allow", "doc:read", "docs/**")]},
    "editor": {"inherits": ["viewer"], "rules": [("allow", "doc:*", "docs/*"), ("deny", "doc:*", "docs/secret/**")]},
    "admin": {"rules": [("allow", "*", "**")]},
    "auditor": {"rules": [("deny", "*", "docs/secret/**")]},
})


def mk(users, **kw):
    return Engine(ROLES, users, **kw)


def test_most_specific_pattern_wins_over_effect():
    e = mk({"u": {"roles": ["editor"], "rules": [("allow", "doc:read", "docs/secret/public/**")]}})
    assert e.check("u", "doc:read", "docs/secret/public/x").allowed          # specific allow beats deny
    assert not e.check("u", "doc:read", "docs/secret/x").allowed
    assert e.check("u", "doc:read", "docs/open/y").allowed
    d = e.explain("u", "doc:read", "docs/secret/x")
    assert d.reason == "deny:docs/secret/**" and d.rule == ("deny", "doc:*", "docs/secret/**")


def test_admin_wildcard_loses_to_specific_deny():
    e = mk({"u": {"roles": ["admin", "auditor"]}})
    assert not e.check("u", "doc:read", "docs/secret/a").allowed
    assert e.check("u", "doc:read", "docs/a").allowed
    assert e.check("u", "anything", "else/where").allowed


def test_action_rank_breaks_pattern_tie():
    e = mk({"u": {"rules": [("deny", "*", "x/*"), ("allow", "doc:read", "x/*")]}})
    assert e.check("u", "doc:read", "x/a").allowed                 # exact action outranks '*'
    assert not e.check("u", "doc:write", "x/a").allowed
    e2 = mk({"u": {"rules": [("deny", "doc:*", "x/*"), ("allow", "doc:read", "x/*"), ("allow", "*", "x/*")]}})
    assert e2.check("u", "doc:read", "x/a").allowed
    assert not e2.check("u", "doc:write", "x/a").allowed           # ns rank 1 beats '*' rank 0
    assert e2.check("u", "other", "x/a").allowed


def test_namespace_action_requires_prefix_with_colon():
    e = mk({"u": {"rules": [("allow", "doc:*", "**")]}})
    assert e.check("u", "doc:read", "a").allowed
    assert not e.check("u", "docx:read", "a").allowed
    assert not e.check("u", "doc", "a").allowed


def test_own_rule_beats_role_rule_then_deny_wins_ties():
    e = mk({"u": {"roles": ["admin"], "rules": [("deny", "*", "**")]}})
    assert not e.check("u", "a", "b").allowed                      # same everything, own rule outranks role's
    e2 = mk({"u": {"rules": [("allow", "a", "p/*"), ("deny", "a", "p/*")]}})
    assert not e2.check("u", "a", "p/x").allowed
    r = ROLES
    e3 = Engine(r, {"u": {"roles": ["viewer"], "rules": [("allow", "doc:read", "docs/**")]}})
    assert e3.explain("u", "doc:read", "docs/x").allowed


def test_unknown_disabled_default():
    e = mk({"u": {"roles": ["admin"], "disabled": True}, "v": {}})
    d = e.check("u", "a", "b")
    assert (d.allowed, d.reason, d.rule) == (False, "disabled", None)
    assert e.check("ghost", "a", "b").reason == "unknown-user"
    assert e.check("v", "a", "b").reason == "default-deny"


def test_user_with_unknown_role_rejected():
    with pytest.raises(ValueError, match="unknown role: nope"):
        mk({"u": {"roles": ["nope"]}})


def test_audit_records_check_not_explain_and_not_invalid():
    e = mk({"u": {"roles": ["viewer"]}}, audit=Audit(limit=2))
    e.explain("u", "doc:read", "docs/a")
    assert e.audit.entries() == []
    e.check("u", "doc:read", "docs/a")
    e.check("u", "doc:read", "nowhere")
    e.check("ghost", "doc:read", "docs/a")
    assert e.audit.entries() == [("u", "doc:read", "nowhere", False), ("ghost", "doc:read", "docs/a", False)]
    with pytest.raises(ValueError):
        e.check("u", "doc:read", "docs/../x")
    assert len(e.audit.entries()) == 2 and e.audit.entries()[-1][0] == "ghost"
    with pytest.raises(ValueError):
        e.explain("ghost", "doc:read", "../x")                       # resource validated before user lookup


def test_resource_normalized_in_decision():
    e = mk({"u": {"roles": ["viewer"]}})
    assert e.check("u", "doc:read", "/docs//a/./b/").allowed
