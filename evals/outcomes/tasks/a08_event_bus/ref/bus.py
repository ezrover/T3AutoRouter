from registry import Registry


class EventBus:
    def __init__(self):
        self._reg = Registry()

    def on(self, event, fn):
        self._reg.add(event, fn)
        return fn

    def once(self, event, fn):
        self._reg.add(event, fn, once=True)
        return fn

    def off(self, event, fn):
        self._reg.remove(event, fn)

    def emit(self, event, *args, **kwargs):
        count = 0
        first_exc = None
        for e in self._reg.snapshot(event):
            if not e.active:
                continue
            if e.once:
                self._reg.discard(event, e)
            count += 1
            try:
                e.fn(*args, **kwargs)
            except Exception as exc:
                if first_exc is None:
                    first_exc = exc
        if first_exc is not None:
            raise first_exc
        return count
