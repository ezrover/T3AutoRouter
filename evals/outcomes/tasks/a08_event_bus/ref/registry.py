class Entry:
    __slots__ = ("fn", "once", "active")

    def __init__(self, fn, once):
        self.fn = fn
        self.once = once
        self.active = True


class Registry:
    def __init__(self):
        self._handlers = {}

    def add(self, event, fn, once=False):
        self._handlers.setdefault(event, []).append(Entry(fn, once))

    def remove(self, event, fn):
        lst = self._handlers.get(event, [])
        for i, e in enumerate(lst):
            if e.fn == fn:
                e.active = False
                del lst[i]
                return

    def discard(self, event, entry):
        entry.active = False
        lst = self._handlers.get(event, [])
        for i, e in enumerate(lst):
            if e is entry:
                del lst[i]
                return

    def snapshot(self, event):
        return list(self._handlers.get(event, []))
