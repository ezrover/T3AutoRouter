"""Workflow context: current state, free-form data, history, idempotency keys.

Context(state, data=None)
  state    current state name
  data     dict, a DEEP copy of the dict passed in
  history  list of (from_state, event, to_state, seq) for successful transitions
  seq      number of successful transitions so far (the last history entry's seq)
  keys     {idempotency key: (event, result)} for successful keyed transitions

snapshot() captures everything above so that restore(snap) puts the context back
EXACTLY as it was: same state, nested data values equal to what they were even if
a hook changed lists or dicts inside data, same history, keys and seq. restore
works IN PLACE: ctx.data, ctx.history and ctx.keys stay the same objects, and a
snapshot can be restored more than once.
"""
import copy


class Snapshot:
    def __init__(self, state, data, history, keys, seq):
        self.state, self.data, self.history, self.keys, self.seq = state, data, history, keys, seq


class Context:
    def __init__(self, state, data=None):
        self.state = state
        self.data = copy.deepcopy(dict(data or {}))
        self.history = []
        self.seq = 0
        self.keys = {}

    def snapshot(self):
        return Snapshot(self.state, copy.deepcopy(self.data), list(self.history),
                        copy.deepcopy(self.keys), self.seq)

    def restore(self, snap):
        self.state = snap.state
        self.data.clear()
        self.data.update(copy.deepcopy(snap.data))
        self.history[:] = snap.history
        self.keys.clear()
        self.keys.update(copy.deepcopy(snap.keys))
        self.seq = snap.seq
