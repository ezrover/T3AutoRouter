"""A small state machine.

T(target, guard=None, action=None, internal=False) describes one transition.
  guard(ctx, payload) -> bool        must not change ctx
  action(ctx, payload) -> result     the value fire() returns
  internal=True: the state does not change (target is ignored, use None) and
  no exit/enter hooks run.
Machine(transitions, on_enter=None, on_exit=None, terminal=()):
  transitions maps (state, event) -> T. The pair ("*", event) is a wildcard used
  only when there is no exact (state, event) entry and the current state is not
  in `terminal`. If an exact entry exists but its guard fails the wildcard is
  NOT tried. on_enter / on_exit map state -> hook(ctx, payload).
new_context(state, data=None) -> history.Context.

fire(ctx, event, **payload) -> action result
  `key` in the payload is reserved (an idempotency key) and is NOT passed to
  guards, actions or hooks.
  1. A key that already succeeded returns the stored result at once, with no
     other effect and no history entry, whatever the current state is. If that
     key was used by a different event: ValueError("key reused"), no change.
  2. No transition for (state, event): InvalidTransition (state unchanged).
     A failing guard: GuardFailed (a subclass of InvalidTransition).
  3. Otherwise, in this order: on_exit[old state] (skipped when internal), then
     the action, then ctx.state is set to the target, then on_enter[new state]
     (skipped when internal). The exit hook and the action see the OLD state, the
     enter hook sees the NEW one. A transition whose target equals its source is
     a normal one: it runs exit and enter.
  4. Only after all hooks succeeded: seq += 1, (old, event, new, seq) is
     appended to history (for an internal transition new == old) and a key, if
     given, is stored as key -> (event, result).
  5. If a hook or the action raises ANY exception, the context is restored
     exactly (see history.Context.snapshot) and the same exception propagates;
     the key is not consumed, so the call can be retried.
can(ctx, event, **payload) -> bool: True when a transition exists and its guard
  passes. It never runs hooks or actions, ignores `key` and returns False
  instead of raising InvalidTransition (exceptions raised by a guard propagate).
"""
from collections import namedtuple

from history import Context

T = namedtuple("T", "target guard action internal", defaults=(None, None, False))


class InvalidTransition(Exception):
    def __init__(self, state, event):
        super().__init__(f"cannot {event} from {state}")
        self.state, self.event = state, event


class GuardFailed(InvalidTransition):
    pass


class Machine:
    def __init__(self, transitions, on_enter=None, on_exit=None, terminal=()):
        self.transitions = transitions
        self.on_enter = on_enter or {}
        self.on_exit = on_exit or {}
        self.terminal = set(terminal)

    def new_context(self, state, data=None):
        return Context(state, data)

    def _find(self, state, event):
        t = self.transitions.get((state, event))
        if t is None and state not in self.terminal:
            t = self.transitions.get(("*", event))
        if t is None:
            raise InvalidTransition(state, event)
        return t

    def can(self, ctx, event, **payload):
        payload.pop("key", None)
        try:
            t = self._find(ctx.state, event)
        except InvalidTransition:
            return False
        return not t.guard or bool(t.guard(ctx, payload))

    def fire(self, ctx, event, **payload):
        key = payload.pop("key", None)
        if key is not None and key in ctx.keys:
            ev, res = ctx.keys[key]
            if ev != event:
                raise ValueError("key reused")
            return res
        t = self._find(ctx.state, event)
        if t.guard and not t.guard(ctx, payload):
            raise GuardFailed(ctx.state, event)
        snap = ctx.snapshot()
        old = ctx.state
        new = old if t.internal else t.target
        try:
            if not t.internal and old in self.on_exit:
                self.on_exit[old](ctx, payload)
            result = t.action(ctx, payload) if t.action else None
            ctx.state = new
            if not t.internal and new in self.on_enter:
                self.on_enter[new](ctx, payload)
            ctx.seq += 1
            ctx.history.append((old, event, new, ctx.seq))
            if key is not None:
                ctx.keys[key] = (event, result)
            return result
        except BaseException:
            ctx.restore(snap)
            raise
