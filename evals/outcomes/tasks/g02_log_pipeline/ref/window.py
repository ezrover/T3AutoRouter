"""Event counting per time window.

tumbling(timestamps, size) -> list of (window_start, count)
  * Windows are [start, start + size) and aligned to the clock: start is always a
    multiple of size (so with size 60, the timestamp 125 is in window 120).
  * The result has one entry for EVERY window from the window of the earliest
    timestamp through the window of the latest, in order, including windows with no
    events (count 0).
  * timestamps are ints in any order, duplicates allowed, negatives allowed
    (windows still align: size 10, timestamp -1 is in window -10).
  * No timestamps -> []. size < 1 raises ValueError.

busiest(windows) -> the (start, count) pair with the highest count; when several
  tie, the one with the smallest start. Empty input -> None.
"""


def tumbling(timestamps, size):
    if size < 1:
        raise ValueError("size must be >= 1")
    ts = sorted(timestamps)
    if not ts:
        return []
    first = ts[0] // size
    last = ts[-1] // size
    counts = [0] * (last - first + 1)
    for t in ts:
        counts[t // size - first] += 1
    return [((first + i) * size, c) for i, c in enumerate(counts)]


def busiest(windows):
    best = None
    for w in windows:
        if best is None or w[1] > best[1] or (w[1] == best[1] and w[0] < best[0]):
            best = w
    return best
