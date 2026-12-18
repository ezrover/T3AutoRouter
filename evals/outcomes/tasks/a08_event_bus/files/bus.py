from registry import Registry


class EventBus:
    def __init__(self):
        self._reg = Registry()

    def on(self, event, fn):
        self._reg.add(event, fn)
        return fn

    def once(self, event, fn):
        def wrapper(*args, **kwargs):
            fn(*args, **kwargs)
            self._reg.remove(event, wrapper)
        wrapper.__wrapped__ = fn
        self._reg.add(event, wrapper)
        return fn

    def off(self, event, fn):
        self._reg.remove(event, fn)

    def emit(self, event, *args, **kwargs):
        count = 0
        for h in self._reg.handlers(event):
            h(*args, **kwargs)
            count += 1
        return count
