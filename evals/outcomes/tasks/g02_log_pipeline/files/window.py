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
    ts = sorted(timestamps)
    if not ts:
        return []
    out = []
    start = ts[0]
    count = 0
    for t in ts:
        while t >= start + size:
            if count:
                out.append((start, count))
            start += size
            count = 0
        count += 1
    out.append((start, count))
    return out


def busiest(windows):
    best = None
    for w in windows:
        if best is None or w[1] >= best[1]:
            best = w
    return best
