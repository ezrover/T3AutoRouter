"""Settings registry guarded by an RWLock."""
from locks import RWLock


class SettingsRegistry:
    def __init__(self, lock=None):
        self.lock = lock or RWLock()
        self._data = {}

    def get(self, key, default=None):
        with self.lock.read():
            return self._data.get(key, default)

    def snapshot(self):
        """Consistent copy of all settings."""
        with self.lock.read():
            return {k: self.get(k) for k in list(self._data)}

    def set(self, key, value):
        with self.lock.write():
            self._data[key] = value

    def update(self, fn):
        """Call fn(data_dict) under the write lock; fn may mutate the dict."""
        with self.lock.write():
            fn(self._data)
