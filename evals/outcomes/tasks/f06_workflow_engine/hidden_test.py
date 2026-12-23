import pytest

from history import Context
from machine import GuardFailed, InvalidTransition, Machine, T
from orders import Order


def build(log, fail_at=None):
    def hook(name):
        def h(ctx, p):
            log.append((name, ctx.state))
            ctx.data.setdefault("trail", []).append(name)
            ctx.data["nested"]["items"].append(name)
            if fail_at == name:
                raise RuntimeError("boom " + name)
        return h

    def action(ctx, p):
        log.append(("action", ctx.state))
        ctx.data["nested"]["items"].append("action")
        if fail_at == "action":
            raise RuntimeError("boom action")
        return {"n": len(log)}

    return Machine(
        {("a", "go"): T("b", None, action), ("b", "go"): T("b", None, action), ("a", "poke"): T(None, None, action, True),
         ("*", "reset"): T("a"), ("b", "stop"): T("end")},
        on_enter={"b": hook("enter_b"), "a": hook("enter_a")},
        on_exit={"a": hook("exit_a"), "b": hook("exit_b")},
        terminal=("end",),
    )


def ctx_for(m):
    return m.new_context("a", {"nested": {"items": []}, "keep": 1})


def test_hook_order_and_visible_state():
    log = []
    m = build(log)
    c = ctx_for(m)
    res = m.fire(c, "go")
    assert log == [("exit_a", "a"), ("action", "a"), ("enter_b", "b")]
    assert res == {"n": 2} and c.state == "b"
    assert c.history == [("a", "go", "b", 1)] and c.seq == 1


def test_self_transition_runs_exit_and_enter_internal_does_not():
    log = []
    m = build(log)
    c = ctx_for(m)
    m.fire(c, "go")
    del log[:]
    m.fire(c, "go")
    assert [x[0] for x in log] == ["exit_b", "action", "enter_b"] and c.state == "b"
    c2 = ctx_for(m)
    del log[:]
    m.fire(c2, "poke")
    assert log == [("action", "a")] and c2.state == "a"
    assert c2.history == [("a", "poke", "a", 1)]


@pytest.mark.parametrize("fail_at", ["exit_a", "action", "enter_b"])
def test_failure_restores_everything_in_place(fail_at):
    log = []
    m = build(log, fail_at)
    c = ctx_for(m)
    data_obj, hist_obj, keys_obj = c.data, c.history, c.keys
    c.history.append(("x", "e", "a", 0))
    c.seq = 5
    c.history[0] = ("x", "e", "a", 5)
    with pytest.raises(RuntimeError, match="boom " + fail_at):
        m.fire(c, "go", key="k1")
    assert c.state == "a" and c.seq == 5 and c.history == [("x", "e", "a", 5)]
    assert c.data == {"nested": {"items": []}, "keep": 1}
    assert c.keys == {}
    assert c.data is data_obj and c.history is hist_obj and c.keys is keys_obj
    assert "trail" not in c.data


def test_failure_then_retry_with_same_key_works():
    log = []
    state = {"fail": True}

    def flaky(ctx, p):
        ctx.data["x"] = ctx.data.get("x", 0) + 1
        if state["fail"]:
            raise ValueError("later")
        return "ok"

    m = Machine({("a", "go"): T("b", None, flaky)})
    c = m.new_context("a")
    with pytest.raises(ValueError):
        m.fire(c, "go", key="K")
    state["fail"] = False
    assert m.fire(c, "go", key="K") == "ok"
    assert c.data["x"] == 1 and c.seq == 1


def test_keys_replay_and_reuse():
    log = []
    m = build(log)
    c = ctx_for(m)
    r1 = m.fire(c, "go", key="K")
    n = len(log)
    r2 = m.fire(c, "go", key="K")
    assert r2 == r1 and len(log) == n and c.seq == 1 and len(c.history) == 1
    m.fire(c, "stop")                                     # state is now end; replay still answers
    assert m.fire(c, "go", key="K") == r1
    with pytest.raises(ValueError, match="key reused"):
        m.fire(c, "stop", key="K")
    assert c.state == "end" and c.seq == 2


def test_key_not_passed_to_hooks():
    seen = []
    m = Machine({("a", "go"): T("b", lambda c, p: seen.append(("guard", dict(p))) or True,
                                lambda c, p: seen.append(("action", dict(p))))},
                on_enter={"b": lambda c, p: seen.append(("enter", dict(p)))})
    c = m.new_context("a")
    m.fire(c, "go", key="K", amount=3)
    assert seen == [("guard", {"amount": 3}), ("action", {"amount": 3}), ("enter", {"amount": 3})]


def test_wildcard_rules():
    m = build([])
    c = ctx_for(m)
    m.fire(c, "reset")
    assert c.state == "a"
    m.fire(c, "go")
    m.fire(c, "stop")
    assert c.state == "end"
    with pytest.raises(InvalidTransition) as e:
        m.fire(c, "reset")                                # no wildcard from a terminal state
    assert (e.value.state, e.value.event) == ("end", "reset") and str(e.value) == "cannot reset from end"
    assert not m.can(c, "reset")


def test_exact_entry_with_failing_guard_blocks_wildcard():
    m = Machine({("a", "x"): T("b", lambda c, p: False), ("*", "x"): T("z")})
    c = m.new_context("a")
    with pytest.raises(GuardFailed):
        m.fire(c, "x")
    assert c.state == "a"
    c2 = m.new_context("q")
    m.fire(c2, "x")
    assert c2.state == "z"


def test_can_has_no_side_effects_and_ignores_key():
    log = []
    m = build(log)
    c = ctx_for(m)
    assert m.can(c, "go") and m.can(c, "poke") and not m.can(c, "stop") and not m.can(c, "nope")
    assert m.can(c, "go", key="K")
    assert log == [] and c.seq == 0 and c.history == [] and c.data == {"nested": {"items": []}, "keep": 1}

    g = Machine({("a", "x"): T("b", lambda c, p: p.get("ok", False))})
    cc = g.new_context("a")
    assert g.can(cc, "x", ok=True) and not g.can(cc, "x")


def test_context_deep_copies_input_and_snapshot_reusable():
    src = {"l": [1]}
    c = Context("s", src)
    src["l"].append(2)
    assert c.data == {"l": [1]}
    snap = c.snapshot()
    c.data["l"].append(9)
    c.restore(snap)
    assert c.data == {"l": [1]}
    c.data["l"].append(7)
    c.restore(snap)
    assert c.data == {"l": [1]}


def test_order_ship_failure_is_atomic():
    o = Order()
    o.pay(500)
    with pytest.raises(GuardFailed):
        o.ship("   ")
    assert o.data == {"paid": 500} and o.state == "paid"
    assert o.ship("  7 Elm  ", key="s1") == "TRK00001"
    assert o.ship("ignored", key="s1") == "TRK00001"
    assert o.data["outbox"] == [("shipped", "TRK00001")] and o.data["next_tracking"] == 2
    assert [h[1] for h in o.history] == ["pay", "ship"]


def test_order_cancel_and_terminal():
    o = Order()
    o.pay(300)
    o.cancel()
    assert o.state == "cancelled" and o.data["refund"] == 300 and o.data["outbox"] == [("cancelled", 300)]
    for ev in (lambda: o.cancel(), lambda: o.note("x"), lambda: o.pay(1)):
        with pytest.raises(InvalidTransition):
            ev()
    o2 = Order()
    o2.cancel()
    assert o2.data["refund"] == 0 and o2.state == "cancelled"
    o3 = Order()
    o3.pay(5)
    o3.ship("a")
    with pytest.raises(GuardFailed):
        o3.cancel()
    assert o3.state == "shipped" and not o3.can("cancel")


def test_order_notes_are_internal_history_entries():
    o = Order()
    o.note("hello")
    o.pay(10)
    o.note("again", key="n1")
    o.note("again", key="n1")
    assert o.state == "paid" and o.data["notes"] == ["hello", "again"]
    assert o.history == [("new", "note", "new", 1), ("new", "pay", "paid", 2), ("paid", "note", "paid", 3)]


def test_order_refund_rules():
    o = Order()
    o.pay(1000)
    o.ship("x")
    o.deliver()
    for bad in (0, -5, 1001):
        with pytest.raises(GuardFailed):
            o.refund(bad)
    assert o.state == "delivered" and "refund" not in o.data
    assert o.refund(250) is None and o.data["refund"] == 250 and o.state == "refunded"
    o2 = Order()
    o2.pay(40)
    o2.ship("x")
    o2.deliver()
    o2.refund()
    assert o2.data["refund"] == 40
    with pytest.raises(InvalidTransition):
        o2.refund()


def test_order_pay_guard_and_two_orders_independent():
    o = Order()
    for bad in (0, -1, 1.5, True, "5", None):
        with pytest.raises(GuardFailed):
            o.pay(bad)
    assert o.history == [] and o.data == {}
    a, b = Order(), Order()
    a.pay(1), b.pay(2)
    a.ship("a"), b.ship("b")
    assert a.data["tracking"] == b.data["tracking"] == "TRK00001"
