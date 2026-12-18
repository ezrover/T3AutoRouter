"""Split a stream of strings into upload batches.

batches(items, max_items, max_bytes) -> iterator of lists of str
  * The cost of an item is len(item.encode("utf-8")) + 1 (a separator byte).
  * A batch holds at most max_items items and its costs add up to at most max_bytes.
  * Order is preserved. Batches are filled greedily: the next item starts a new batch
    only when it would break either limit. No empty batch is ever produced.
  * max_items < 1 or max_bytes < 1 raises ValueError immediately when batches() is
    called (before anything is iterated).
  * An item whose cost alone exceeds max_bytes raises ValueError when the iterator
    reaches it; batches yielded before that are unaffected, and the failing item is
    not part of any batch, and the batch being filled at that moment is dropped (not
    yielded).
  * items may be any iterable, including a generator or an endless one: it is
    consumed lazily, one item at a time, and a batch is yielded as soon as the next
    item shows it is full (or the input ends).
"""


def batches(items, max_items, max_bytes):
    if max_items < 1 or max_bytes < 1:
        raise ValueError("limits must be >= 1")
    return _batches(items, max_items, max_bytes)


def _batches(items, max_items, max_bytes):
    batch, used = [], 0
    for item in items:
        cost = len(item.encode("utf-8")) + 1
        if cost > max_bytes:
            raise ValueError(f"item too large: {cost} > {max_bytes}")
        if batch and (len(batch) == max_items or used + cost > max_bytes):
            yield batch
            batch, used = [], 0
        batch.append(item)
        used += cost
    if batch:
        yield batch
