from engine import Engine
from matcher import match
from roles import RoleSet

ROLES = RoleSet({
    "viewer": {"rules": [("allow", "doc:read", "docs/**")]},
    "editor": {"inherits": ["viewer"], "rules": [("allow", "doc:write", "docs/*")]},
})


def test_match():
    assert match("docs/*", "docs/a")
    assert match("a/b", "/a//b/")
    assert not match("docs/a", "docs/b")


def test_engine_basic():
    e = Engine(ROLES, {"ann": {"roles": ["editor"]}})
    assert e.check("ann", "doc:read", "docs/x/y").allowed
    assert e.check("ann", "doc:write", "docs/x").allowed
    assert not e.check("ann", "doc:delete", "docs/x").allowed
    assert len(e.audit.entries()) == 3
