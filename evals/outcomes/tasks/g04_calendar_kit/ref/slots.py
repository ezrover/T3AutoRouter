"""Free time finder. Times are integer minutes.

free_slots(busy, day_start, day_end, min_len) -> list of (start, end)
  busy: list of (start, end) half-open intervals, in any order. They may overlap,
  touch, lie partly or fully outside the day, or be empty/reversed (end <= start);
  empty and reversed ones are ignored.
  Result: the gaps inside [day_start, day_end) not covered by any busy interval and
  at least min_len minutes long, in increasing order.
  min_len < 1 raises ValueError. day_end <= day_start gives [].
"""


def free_slots(busy, day_start, day_end, min_len):
    if min_len < 1:
        raise ValueError("min_len must be >= 1")
    if day_end <= day_start:
        return []
    out = []
    cur = day_start
    for s, e in sorted(b for b in busy if b[1] > b[0]):
        s = max(s, day_start)
        if s >= day_end:
            break
        if s - cur >= min_len:
            out.append((cur, s))
        cur = max(cur, e)
        if cur >= day_end:
            return out
    if day_end - cur >= min_len:
        out.append((cur, day_end))
    return out
