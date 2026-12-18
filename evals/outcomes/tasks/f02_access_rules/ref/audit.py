"""Bounded decision log (see starter docstring)."""


class Audit:
    def __init__(self, limit=100):
        self.limit = limit
        self._items = []

    def record(self, user, action, resource, allowed):
        self._items.append((user, action, resource, allowed))
        if len(self._items) > self.limit:
            del self._items[: len(self._items) - self.limit]

    def entries(self):
        return list(self._items)
