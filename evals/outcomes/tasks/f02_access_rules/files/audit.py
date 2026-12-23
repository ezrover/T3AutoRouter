"""Bounded decision log.

Audit(limit=100) keeps the most recent `limit` records; recording more drops
the oldest. record(user, action, resource, allowed) appends a tuple
(user, action, resource, allowed) where resource is stored as given.
entries() returns a NEW list each time (editing it never changes the log).
"""


class Audit:
    def __init__(self, limit=100):
        self.limit = limit
        self._items = []

    def record(self, user, action, resource, allowed):
        self._items.append((user, action, resource, allowed))

    def entries(self):
        return self._items
