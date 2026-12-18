class Registry:
    def __init__(self):
        self._handlers = {}

    def add(self, event, fn):
        self._handlers.setdefault(event, []).append(fn)

    def remove(self, event, fn):
        lst = self._handlers.get(event, [])
        if fn in lst:
            lst.remove(fn)

    def handlers(self, event):
        return self._handlers.setdefault(event, [])
