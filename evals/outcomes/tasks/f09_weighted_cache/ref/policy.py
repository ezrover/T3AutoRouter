"""Eviction planning.

plan_eviction(entries, need) -> list of keys | None
  entries: list of (key, weight, pinned) in LRU order (least recently used
  first). need: how much weight must be freed.
  * need <= 0 -> [] (nothing to evict).
  * Otherwise take unpinned entries from the least recently used end, one after
    another, until the freed weight is at least `need`; return those keys in
    that order. Pinned entries are never chosen and never skipped over in a way
    that changes the order of the others.
  * If all unpinned entries together are not enough, return None (nothing is to
    be evicted at all in that case).
"""


def plan_eviction(entries, need):
    if need <= 0:
        return []
    out, freed = [], 0
    for key, weight, pinned in entries:
        if pinned:
            continue
        out.append(key)
        freed += weight
        if freed >= need:
            return out
    return None
