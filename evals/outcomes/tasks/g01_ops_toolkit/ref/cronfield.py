"""Expand one cron field into the values it matches.

parse_field(spec, lo, hi) -> sorted list of unique ints within lo..hi (inclusive)

spec is a comma separated list of items, each one of:
  *        every value lo..hi
  a        the single value a
  a-b      a through b INCLUSIVE
  */n      every n-th value starting at lo        (lo, lo+n, ...)
  a-b/n    every n-th value of a-b starting at a
  a/n      every n-th value starting at a up to hi
Raises ValueError for: an empty item, anything that is not an integer, a value
outside lo..hi, a range with a > b, a step below 1.
"""


def parse_field(spec, lo, hi):
    out = set()
    for part in spec.split(","):
        if not part:
            raise ValueError("empty item")
        step = 1
        has_step = "/" in part
        if has_step:
            part, s = part.split("/", 1)
            step = int(s)
            if step < 1:
                raise ValueError("step must be >= 1")
        if part == "*":
            a, b = lo, hi
        elif "-" in part:
            x, y = part.split("-", 1)
            a, b = int(x), int(y)
        else:
            a = int(part)
            b = hi if has_step else a
        if a > b or a < lo or b > hi:
            raise ValueError(f"out of range: {part!r}")
        out.update(range(a, b + 1, step))
    return sorted(out)
