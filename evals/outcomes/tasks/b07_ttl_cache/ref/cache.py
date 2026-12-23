from collections import OrderedDict


class TTLCache:
    def __init__(self, capacity, ttl, clock):
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self._data = OrderedDict()  # key -> (value, expires_at)

    def _purge(self):
        now = self.clock.now()
        for k in [k for k, (_, e) in self._data.items() if now >= e]:
            del self._data[k]

    def set(self, key, value, ttl=None):
        life = self.ttl if ttl is None else ttl
        self._data[key] = (value, self.clock.now() + life)
        self._data.move_to_end(key)
        if len(self._data) > self.capacity:
            self._purge()
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)

    def get(self, key, default=None):
        item = self._data.get(key)
        if item is None:
            return default
        value, expires = item
        if self.clock.now() >= expires:
            del self._data[key]
            return default
        self._data.move_to_end(key)
        return value

    def delete(self, key):
        item = self._data.pop(key, None)
        return item is not None and self.clock.now() < item[1]

    def __contains__(self, key):
        item = self._data.get(key)
        return item is not None and self.clock.now() < item[1]

    def __len__(self):
        self._purge()
        return len(self._data)

    def keys(self):
        self._purge()
        return list(self._data)
