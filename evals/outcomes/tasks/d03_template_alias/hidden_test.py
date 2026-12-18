import pytest
from dispatch import send
from message import Message
from registry import Registry
from template import Template


def reg_with(*ts):
    r = Registry()
    for t in ts:
        r.register(t)
    return r


def test_default_recipients_not_shared_between_templates():
    a = Template("a", "s")
    b = Template("b", "s")
    a.recipients.append("x@example.com")
    assert b.recipients == []
    assert Template("c", "s").recipients == []


def test_template_copies_inputs():
    rec, hdr = ["a@example.com"], {"k": "v"}
    t = Template("t", "s", recipients=rec, headers=hdr)
    rec.append("late@example.com")
    hdr["z"] = 1
    assert t.recipients == ["a@example.com"] and t.headers == {"k": "v"}


def test_send_does_not_change_template_or_leak_between_messages():
    t = Template("w", "Hi {n}", "b", ["ops@example.com"], {"A": "1"})
    reg, out = reg_with(t), []
    m1 = send(reg, out, "w", {"n": "a"}, ["bo@example.com"])
    m2 = send(reg, out, "w", {"n": "b"})
    assert m1.recipients == ["ops@example.com", "bo@example.com"]
    assert m2.recipients == ["ops@example.com"]
    assert t.recipients == ["ops@example.com"]
    assert t.headers == {"A": "1"}
    assert m2.headers == {"A": "1", "X-Template": "w"}
    m2.recipients.append("q@example.com")
    m2.headers["B"] = "2"
    assert t.recipients == ["ops@example.com"] and t.headers == {"A": "1"}


def test_message_attributes_independent_of_template_list():
    t = Template("w", "s", recipients=["a@example.com"])
    m = Message(t, {})
    t.recipients.append("b@example.com")
    assert m.recipients == ["a@example.com"]


def test_dedupe_case_insensitive_keeps_order_and_first_spelling():
    t = Template("w", "s", recipients=["Zed@example.com", "amy@example.com"])
    m = Message(t, {}).add_recipients(["AMY@example.com", "bob@example.com", "zed@example.com", "BOB@example.com", "cy@example.com"])
    assert m.recipients == ["Zed@example.com", "amy@example.com", "bob@example.com", "cy@example.com"]


def test_extra_recipients_input_not_modified():
    t = Template("w", "s", recipients=["a@example.com"])
    extra = ["c@example.com", "B@example.com", "c@example.com"]
    send(reg_with(t), [], "w", {}, extra)
    assert extra == ["c@example.com", "B@example.com", "c@example.com"]


def test_extra_recipients_generator_ok():
    t = Template("w", "s", recipients=["a@example.com"])
    m = send(reg_with(t), [], "w", {}, (x for x in ["b@example.com"]))
    assert m.recipients == ["a@example.com", "b@example.com"]


def test_derive_isolation_headers_and_recipients():
    p = Template("p", "S", "B", ["a@example.com"], {"A": "1", "B": "2"})
    c = p.derive("c", headers={"B": "9", "C": "3"})
    assert c.headers == {"A": "1", "B": "9", "C": "3"}
    assert p.headers == {"A": "1", "B": "2"}
    c.headers["D"] = "4"
    c.recipients.append("z@example.com")
    assert p.headers == {"A": "1", "B": "2"} and p.recipients == ["a@example.com"]
    p.headers["P"] = "x"
    p.recipients.append("late@example.com")
    assert "P" not in c.headers and c.recipients == ["a@example.com", "z@example.com"]


def test_derive_replace_recipients_copies_given_list():
    p = Template("p", "S", recipients=["a@example.com"])
    given = ["n@example.com"]
    c = p.derive("c", recipients=given)
    given.append("m@example.com")
    assert c.recipients == ["n@example.com"]
    assert p.recipients == ["a@example.com"]


def test_derive_without_headers_change_and_unknown():
    p = Template("p", "S", headers={"A": "1"})
    c = p.derive("c", body="new")
    assert c.headers == {"A": "1"} and c.body == "new"
    with pytest.raises(TypeError):
        p.derive("d", sbject="x")


def test_sibling_derivations_are_independent():
    p = Template("p", "S", headers={"A": "1"})
    c1 = p.derive("c1", headers={"X": "1"})
    c2 = p.derive("c2", headers={"Y": "2"})
    assert c1.headers == {"A": "1", "X": "1"}
    assert c2.headers == {"A": "1", "Y": "2"}
    assert p.headers == {"A": "1"}


def test_registry_template_stays_unmodified_after_derived_send():
    w = Template("welcome", "Hi", recipients=["ops@example.com"], headers={"A": "1"})
    r = w.derive("reminder", subject="Remind")
    reg, out = reg_with(w, r), []
    send(reg, out, "reminder", {}, ["x@example.com"])
    assert w.headers == {"A": "1"} and r.headers == {"A": "1"}
    assert w.recipients == ["ops@example.com"] and r.recipients == ["ops@example.com"]
