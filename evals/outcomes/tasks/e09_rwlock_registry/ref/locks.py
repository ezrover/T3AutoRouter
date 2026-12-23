"""Readers-writer lock (writer preferring, re-entrant for readers)."""
import threading
from contextlib import contextmanager


class RWLock:
    def __init__(self):
        self._cond = threading.Condition()
        self._readers = {}  # thread id -> hold count
        self._writer = None  # thread id
        self._writer_reads = 0
        self._waiting = 0

    @property
    def active_readers(self):
        with self._cond:
            return len(self._readers)

    @property
    def waiting_writers(self):
        with self._cond:
            return self._waiting

    @property
    def writer_active(self):
        with self._cond:
            return self._writer is not None

    def acquire_read(self, timeout=None):
        me = threading.get_ident()
        with self._cond:
            if self._writer == me:
                self._writer_reads += 1
                return True
            if me in self._readers:
                self._readers[me] += 1
                return True
            if not self._cond.wait_for(lambda: self._writer is None and self._waiting == 0, timeout):
                return False
            self._readers[me] = 1
            return True

    def release_read(self):
        me = threading.get_ident()
        with self._cond:
            if self._writer == me and self._writer_reads > 0:
                self._writer_reads -= 1
            elif me in self._readers:
                self._readers[me] -= 1
                if self._readers[me] == 0:
                    del self._readers[me]
                    self._cond.notify_all()
            else:
                raise RuntimeError("read lock not held by this thread")

    def acquire_write(self, timeout=None):
        me = threading.get_ident()
        with self._cond:
            if self._writer == me:
                raise RuntimeError("write lock is not re-entrant")
            if me in self._readers:
                raise RuntimeError("cannot upgrade a read lock")
            self._waiting += 1
            try:
                ok = self._cond.wait_for(lambda: self._writer is None and not self._readers, timeout)
            finally:
                self._waiting -= 1
            if not ok:
                self._cond.notify_all()
                return False
            self._writer = me
            return True

    def release_write(self):
        with self._cond:
            if self._writer != threading.get_ident():
                raise RuntimeError("write lock not held by this thread")
            self._writer = None
            self._writer_reads = 0
            self._cond.notify_all()

    @contextmanager
    def read(self):
        self.acquire_read()
        try:
            yield
        finally:
            self.release_read()

    @contextmanager
    def write(self):
        self.acquire_write()
        try:
            yield
        finally:
            self.release_write()
