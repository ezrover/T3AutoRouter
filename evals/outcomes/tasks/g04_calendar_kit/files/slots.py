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
    out = []
    cur = day_start
    for s, e in sorted(busy):
        if s - cur >= min_len:
            out.append((cur, s))
        cur = e
    if day_end - cur >= min_len:
        out.append((cur, day_end))
    return out
