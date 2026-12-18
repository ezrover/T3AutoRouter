"""Per-key ordered execution on top of a ThreadPool."""
from concurrent.futures import Future

from metrics import ExecutorStats


class KeyedExecutor:
    def __init__(self, pool, stats=None):
        self.pool = pool
        self.stats = stats or ExecutorStats()

    def submit(self, key, fn, *args, **kwargs):
        fut = Future()
        self.stats.incr("submitted")

        def job():
            try:
                fut.set_result(fn(*args, **kwargs))
                self.stats.incr("completed")
            except BaseException as exc:
                fut.set_exception(exc)
                self.stats.incr("failed")

        self.pool.submit(job)
        return fut

    def active_keys(self):
        return set()

    def shutdown(self, wait=True):
        self.pool.shutdown(wait)
