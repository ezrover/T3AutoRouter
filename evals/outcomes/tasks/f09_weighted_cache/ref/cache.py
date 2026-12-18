"""Weighted cache with expiry, pinning and LRU eviction.

Cache(max_weight, clock, default_ttl=None)
  max_weight is an int >= 1, clock a zero-argument callable returning the time,
  default_ttl None (never expires) or a number > 0; otherwise ValueError.
  An entry set at time t with ttl lives while clock() < t + ttl: at exactly
  t + ttl it is already expired.

  set(key, value, weight=1, ttl=None, pinned=False)
      ttl None uses default_ttl. A ttl <= 0 or a weight that is not an int >= 1
      (bool excluded) is ValueError. A weight larger than max_weight raises
      CacheFull. set replaces any previous entry for the key entirely (value,
      weight, expiry and pin) and makes it the most recently used.
      Capacity: the live weight after the set must not exceed max_weight. If it
      would, entries are evicted with policy.plan_eviction over the live
      unpinned entries other than `key`, in LRU order (counted in stats
      "evictions"). If that is not enough, CacheFull is raised and NOTHING
      changes (no entry removed or evicted, no counter touched, the old value of
      the key stays). When the set succeeds every expired entry is removed first
      (counted in "expirations") and its weight is not counted.
  get(key, default=None): a live entry is a hit (stats "hits") and becomes the
      most recently used. A missing key is a miss ("misses"). An expired entry
      is removed, counted in "expirations", and is a miss.
  peek(key, default=None): the value of a live entry, with no stat changes, no
      recency change and no removal; otherwise default.
  pin(key) / unpin(key): KeyError when there is no live entry. Pinned entries are
      never evicted but do expire. Neither changes recency.
  delete(key) -> True when a live entry was removed. An expired entry found is
      removed, counted in "expirations", and gives False. Missing gives False.
  purge() -> number of expired entries removed (all counted in "expirations").
  len(cache), key in cache, weight() and keys() only consider LIVE entries;
      keys() lists them least recently used first; `in` changes nothing.
  stats() -> {"hits", "misses", "evictions", "expirations"} (copy of counters).
"""
from collections import OrderedDict

from policy import plan_eviction


class CacheFull(Exception):
    pass


class Cache:
    def __init__(self, max_weight, clock, default_ttl=None):
        if type(max_weight) is not int or max_weight < 1:
            raise ValueError("max_weight must be an int >= 1")
        if default_ttl is not None and default_ttl <= 0:
            raise ValueError("default_ttl must be > 0")
        self.max_weight = max_weight
        self._clock = clock
        self.default_ttl = default_ttl
        self._e = OrderedDict()          # key -> [value, weight, expires, pinned]
        self._stats = {"hits": 0, "misses": 0, "evictions": 0, "expirations": 0}

    def _live(self, e):
        return e[2] is None or self._clock() < e[2]

    def _drop_expired(self):
        dead = [k for k, e in self._e.items() if not self._live(e)]
        for k in dead:
            del self._e[k]
        self._stats["expirations"] += len(dead)
        return len(dead)

    def set(self, key, value, weight=1, ttl=None, pinned=False):
        ttl = self.default_ttl if ttl is None else ttl
        if ttl is not None and ttl <= 0:
            raise ValueError("ttl must be > 0")
        if type(weight) is not int or weight < 1:
            raise ValueError("weight must be an int >= 1")
        if weight > self.max_weight:
            raise CacheFull(key)
        live = [(k, e) for k, e in self._e.items() if self._live(e) and k != key]
        total = sum(e[1] for _, e in live)
        victims = plan_eviction([(k, e[1], e[3]) for k, e in live], total + weight - self.max_weight)
        if victims is None:
            raise CacheFull(key)
        self._drop_expired()
        self._e.pop(key, None)
        for k in victims:
            del self._e[k]
        self._stats["evictions"] += len(victims)
        self._e[key] = [value, weight, None if ttl is None else self._clock() + ttl, bool(pinned)]

    def get(self, key, default=None):
        e = self._e.get(key)
        if e is None:
            self._stats["misses"] += 1
            return default
        if not self._live(e):
            del self._e[key]
            self._stats["expirations"] += 1
            self._stats["misses"] += 1
            return default
        self._e.move_to_end(key)
        self._stats["hits"] += 1
        return e[0]

    def peek(self, key, default=None):
        e = self._e.get(key)
        if e is None or not self._live(e):
            return default
        return e[0]

    def _entry(self, key):
        e = self._e.get(key)
        if e is None or not self._live(e):
            raise KeyError(key)
        return e

    def pin(self, key):
        self._entry(key)[3] = True

    def unpin(self, key):
        self._entry(key)[3] = False

    def delete(self, key):
        e = self._e.pop(key, None)
        if e is None:
            return False
        if not self._live(e):
            self._stats["expirations"] += 1
            return False
        return True

    def purge(self):
        return self._drop_expired()

    def __len__(self):
        return sum(1 for e in self._e.values() if self._live(e))

    def __contains__(self, key):
        e = self._e.get(key)
        return e is not None and self._live(e)

    def weight(self):
        return sum(e[1] for e in self._e.values() if self._live(e))

    def keys(self):
        return [k for k, e in self._e.items() if self._live(e)]

    def stats(self):
        return dict(self._stats)
