from dispatch import send
from registry import Registry
from template import Template


def test_send_basic():
    reg = Registry()
    reg.register(Template("welcome", "Hi {user}", "Body {user}", ["ops@example.com"]))
    out = []
    m = send(reg, out, "welcome", {"user": "bo"}, ["bo@example.com"])
    assert m.subject == "Hi bo"
    assert m.recipients == ["ops@example.com", "bo@example.com"]
    assert m.headers["X-Template"] == "welcome"
    assert out == [m]


def test_derive_replaces_subject():
    a = Template("a", "S", "B", ["x@example.com"])
    b = a.derive("b", subject="T")
    assert (b.subject, b.body, b.recipients) == ("T", "B", ["x@example.com"])
