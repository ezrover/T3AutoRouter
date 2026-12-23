"""Duplicate call suppression."""
import threading


class _Call:
    def __init__(self):
        self.done = threading.Event()
        self.value = None
        self.error = None
        self.waiting = 0


class SingleFlight:
    def __init__(self):
        self._lock = threading.Lock()
        self._calls = {}

    def do(self, key, fn):
        with self._lock:
            call = self._calls.get(key)
            if call is not None:
                call.waiting += 1
                leader = False
            else:
                call = _Call()
                call.waiting = 1
                self._calls[key] = call
                leader = True
        try:
            if leader:
                try:
                    call.value = fn()
                except BaseException as exc:
                    call.error = exc
                finally:
                    with self._lock:
                        if self._calls.get(key) is call:
                            del self._calls[key]
                    call.done.set()
            else:
                call.done.wait()
            if call.error is not None:
                raise call.error
            return call.value
        finally:
            with self._lock:
                call.waiting -= 1

    def waiters(self, key):
        with self._lock:
            call = self._calls.get(key)
            return call.waiting if call is not None else 0

    def forget(self, key):
        with self._lock:
            self._calls.pop(key, None)
