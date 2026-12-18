"""Shortest window containing all required tags."""


def shortest_window(events, required):
    """See report docs: smallest ts span over contiguous slices events[i..j]
    containing every required tag; ties -> smallest i, then smallest j.
    Returns (i, j) or None; ValueError if required is empty."""
    need = set(required)
    if not need:
        raise ValueError("required must not be empty")
    best = None
    for i in range(len(events)):
        seen = set()
        for j in range(i, len(events)):
            if events[j].tag in need:
                seen.add(events[j].tag)
            if len(seen) == len(need):
                span = events[j].ts - events[i].ts
                if best is None or span < best[0]:
                    best = (span, i, j)
                break
    return None if best is None else (best[1], best[2])
