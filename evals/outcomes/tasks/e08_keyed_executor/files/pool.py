"""Minimal fixed-size thread pool."""
import queue
import threading

_STOP = object()


class ThreadPool:
    def __init__(self, size):
        self.size = size
        self._q = queue.Queue()
        self._closed = False
        self._lock = threading.Lock()
        self._threads = [threading.Thread(target=self._run, daemon=True) for _ in range(size)]
        for t in self._threads:
            t.start()

    def _run(self):
        while True:
            job = self._q.get()
            if job is _STOP:
                return
            job()

    def submit(self, job):
        """Run the zero-argument callable job on a worker. Jobs must not raise."""
        with self._lock:
            if self._closed:
                raise RuntimeError("pool is shut down")
            self._q.put(job)

    def shutdown(self, wait=True):
        """Stop accepting jobs; jobs already queued still run."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            for _ in self._threads:
                self._q.put(_STOP)
        if wait:
            for t in self._threads:
                t.join()
