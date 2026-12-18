"""Shortest window containing all required tags."""


def shortest_window(events, required):
    """See report docs: smallest ts span over contiguous slices events[i..j]
    containing every required tag; ties -> smallest i, then smallest j.
    Returns (i, j) or None; ValueError if required is empty."""
    need = set(required)
    if not need:
        raise ValueError("required must not be empty")
    n = len(events)
    counts = dict.fromkeys(need, 0)
    have = 0
    j = 0  # exclusive end
    best = None
    for i in range(n):
        while have < len(need) and j < n:
            t = events[j].tag
            if t in counts:
                if counts[t] == 0:
                    have += 1
                counts[t] += 1
            j += 1
        if have < len(need):
            break
        span = events[j - 1].ts - events[i].ts
        if best is None or span < best[0]:
            best = (span, i, j - 1)
        t = events[i].tag
        if t in counts:
            counts[t] -= 1
            if counts[t] == 0:
                have -= 1
    return None if best is None else (best[1], best[2])
