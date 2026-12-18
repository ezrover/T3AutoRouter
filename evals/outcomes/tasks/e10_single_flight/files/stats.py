"""Thread-safe counters."""
import threading


class CacheStats:
    def __init__(self):
        self._lock = threading.Lock()
        self._c = {"hits": 0, "loads": 0}

    def incr(self, name):
        with self._lock:
            self._c[name] += 1

    def snapshot(self):
        with self._lock:
            return dict(self._c)
