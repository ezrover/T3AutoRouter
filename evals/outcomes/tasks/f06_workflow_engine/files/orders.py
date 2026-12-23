"""Order workflow built on machine.Machine.

States: new, paid, shipped, delivered, cancelled, refunded. Terminal: cancelled, refunded.
Events (each is a method of Order taking an optional key=None):
  pay(amount)      new -> paid        guard: amount is an int (not bool) > 0
                                      action: data["paid"] = amount; returns amount
  ship(address)    paid -> shipped    guard: address is a str that is not blank
                                      action: data["address"] = address.strip();
                                      data["tracking"] = "TRK%05d" % n with n taken from
                                      data["next_tracking"] (starts at 1, then +1);
                                      returns the tracking code
                                      on_enter(shipped): append ("shipped", tracking) to data["outbox"]
  deliver()        shipped -> delivered
  cancel()         new or paid -> cancelled, through the wildcard transition
                                      guard: state in (new, paid); action: data["refund"] = data.get("paid", 0)
                                      on_enter(cancelled): append ("cancelled", refund) to data["outbox"]
  refund(amount=None) delivered -> refunded
                                      guard: amount None or 0 < amount <= data["paid"]
                                      action: data["refund"] = paid if amount is None else amount
  note(text)       any non-terminal state, internal (no state change, no hooks)
                                      action: append text to data["notes"]
Order.state, Order.data, Order.history expose the context; Order.can(event, **payload).
"""
from machine import Machine, T


def _pay_guard(ctx, p):
    a = p.get("amount")
    return isinstance(a, int) and a > 0


def _pay(ctx, p):
    ctx.data["paid"] = p["amount"]
    return p["amount"]


def _ship_guard(ctx, p):
    a = p.get("address")
    return isinstance(a, str) and a.strip() != ""


def _ship(ctx, p):
    n = ctx.data.get("next_tracking", 1)
    ctx.data["next_tracking"] = n + 1
    ctx.data["address"] = p["address"].strip()
    ctx.data["tracking"] = "TRK%05d" % n
    return ctx.data["tracking"]


def _cancel_guard(ctx, p):
    return ctx.state in ("new", "paid")


def _cancel(ctx, p):
    ctx.data["refund"] = ctx.data.get("paid", 0)


def _refund_guard(ctx, p):
    a = p.get("amount")
    return a is None or 0 < a <= ctx.data.get("paid", 0)


def _refund(ctx, p):
    a = p.get("amount")
    ctx.data["refund"] = ctx.data["paid"] if a is None else a


def _note(ctx, p):
    ctx.data.setdefault("notes", []).append(p["text"])


def _enter_shipped(ctx, p):
    ctx.data.setdefault("outbox", []).append(("shipped", ctx.data["tracking"]))


def _enter_cancelled(ctx, p):
    ctx.data.setdefault("outbox", []).append(("cancelled", ctx.data["refund"]))


MACHINE = Machine(
    {
        ("new", "pay"): T("paid", _pay_guard, _pay),
        ("paid", "ship"): T("shipped", _ship_guard, _ship),
        ("shipped", "deliver"): T("delivered"),
        ("*", "cancel"): T("cancelled", _cancel_guard, _cancel),
        ("delivered", "refund"): T("refunded", _refund_guard, _refund),
        ("*", "note"): T(None, None, _note, True),
    },
    on_enter={"shipped": _enter_shipped, "cancelled": _enter_cancelled},
    terminal=("cancelled", "refunded"),
)


class Order:
    def __init__(self):
        self.ctx = MACHINE.new_context("new")

    state = property(lambda self: self.ctx.state)
    data = property(lambda self: self.ctx.data)
    history = property(lambda self: self.ctx.history)

    def can(self, event, **payload):
        return MACHINE.can(self.ctx, event, **payload)

    def pay(self, amount, key=None):
        return MACHINE.fire(self.ctx, "pay", amount=amount, key=key)

    def ship(self, address, key=None):
        return MACHINE.fire(self.ctx, "ship", address=address, key=key)

    def deliver(self, key=None):
        return MACHINE.fire(self.ctx, "deliver", key=key)

    def cancel(self, key=None):
        return MACHINE.fire(self.ctx, "cancel", key=key)

    def refund(self, amount=None, key=None):
        return MACHINE.fire(self.ctx, "refund", amount=amount, key=key)

    def note(self, text, key=None):
        return MACHINE.fire(self.ctx, "note", text=text, key=key)
