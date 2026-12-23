"""Per-key ordered execution on top of a ThreadPool."""
import threading
from collections import deque
from concurrent.futures import Future

from metrics import ExecutorStats


class KeyedExecutor:
    def __init__(self, pool, stats=None):
        self.pool = pool
        self.stats = stats or ExecutorStats()
        self._cond = threading.Condition()
        self._queues = {}  # key -> deque of jobs; present while the key has work
        self._pending = 0
        self._closed = False

    def submit(self, key, fn, *args, **kwargs):
        fut = Future()

        def job():
            try:
                result = fn(*args, **kwargs)
            except BaseException as exc:
                self.stats.incr("failed")
                fut.set_exception(exc)
            else:
                self.stats.incr("completed")
                fut.set_result(result)

        with self._cond:
            if self._closed:
                raise RuntimeError("executor is shut down")
            self.stats.incr("submitted")
            self._pending += 1
            q = self._queues.get(key)
            if q is not None:
                q.append(job)
                return fut
            self._queues[key] = deque([job])
            try:
                self.pool.submit(lambda: self._drain(key))
            except BaseException:
                del self._queues[key]
                self._pending -= 1
                raise
        return fut

    def _drain(self, key):
        while True:
            with self._cond:
                q = self._queues[key]
                job = q[0]
            job()
            with self._cond:
                q.popleft()
                self._pending -= 1
                if not q:
                    del self._queues[key]
                    self._cond.notify_all()
                    return

    def active_keys(self):
        with self._cond:
            return set(self._queues)

    def shutdown(self, wait=True):
        with self._cond:
            self._closed = True
            if wait:
                while self._pending:
                    self._cond.wait()
        self.pool.shutdown(wait)
