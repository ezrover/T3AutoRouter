"""Thread-safe counters."""
import threading


class ExecutorStats:
    def __init__(self):
        self._lock = threading.Lock()
        self._c = {"submitted": 0, "completed": 0, "failed": 0}

    def incr(self, name):
        with self._lock:
            self._c[name] += 1

    def snapshot(self):
        with self._lock:
            return dict(self._c)
