"""Read-through loading on top of Cache.

get_or_load(cache, key, loader, ttl=None, neg_ttl=5, weigher=None)
  * a live entry is returned as is (cached None is a real value, not a miss).
  * on a miss, loader(key) is called once. Its value is cached with weight
    weigher(value) (1 when weigher is None) and `ttl` (None = the cache default).
    A value that cannot be cached because CacheFull is raised is returned
    anyway; an invalid weight still raises ValueError.
  * if loader raises KeyError the absence is cached for neg_ttl (weight 1): until
    it expires, calls raise KeyError(key) without calling the loader again. The
    first call re-raises the loader's own exception. If caching it raises
    CacheFull nothing is cached.
  * any other exception from loader propagates and nothing is cached.
  Every call does exactly one cache.get, so stats count it once (a negative
  entry is a hit).
"""
from cache import CacheFull

_MISSING = object()
_NEGATIVE = object()


def get_or_load(cache, key, loader, ttl=None, neg_ttl=5, weigher=None):
    v = cache.get(key, _MISSING)
    if v is _NEGATIVE:
        raise KeyError(key)
    if v is not _MISSING:
        return v
    try:
        val = loader(key)
    except KeyError:
        try:
            cache.set(key, _NEGATIVE, weight=1, ttl=neg_ttl)
        except CacheFull:
            pass
        raise
    try:
        cache.set(key, val, weight=weigher(val) if weigher else 1, ttl=ttl)
    except CacheFull:
        pass
    return val
