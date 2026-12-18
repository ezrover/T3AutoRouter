"""Loading cache."""
import threading

from flight import SingleFlight
from stats import CacheStats

_MISSING = object()


class LoadingCache:
    def __init__(self, loader, flight=None):
        self.loader = loader
        self.flight = flight or SingleFlight()
        self.stats = CacheStats()
        self._lock = threading.Lock()
        self._data = {}
        self._gen = {}

    def get(self, key):
        with self._lock:
            value = self._data.get(key, _MISSING)
        if value is not _MISSING:
            self.stats.incr("hits")
            return value
        return self.flight.do(key, lambda: self._load(key))

    def _load(self, key):
        with self._lock:
            gen = self._gen.get(key, 0)
        self.stats.incr("loads")
        value = self.loader(key)
        with self._lock:
            if self._gen.get(key, 0) == gen:
                self._data[key] = value
        return value

    def peek(self, key, default=None):
        """Cached value without loading, or default."""
        with self._lock:
            return self._data.get(key, default)

    def invalidate(self, key):
        with self._lock:
            self._gen[key] = self._gen.get(key, 0) + 1
            self._data.pop(key, None)
        self.flight.forget(key)
