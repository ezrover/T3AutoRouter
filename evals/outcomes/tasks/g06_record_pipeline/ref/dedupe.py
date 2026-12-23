"""Remove duplicate records.

dedupe(records, key_fields, keep="first") -> list
  records: list of dicts. Two records are duplicates when their keys are equal. The
  key is the tuple of the values of key_fields, where
    * a str value is stripped of surrounding whitespace and compared case-insensitively
      (str.casefold);
    * any other value is compared as it is (None, ints, ...);
    * a field the record does not have counts as None.
  keep="first": the first record of each group is kept. keep="last": the last record
  of each group is kept. In both cases the kept record stands at the position where
  the group FIRST appeared, so the output order is the order of first appearance.
  The kept records are the original dict objects (no copies); input is not changed.
  key_fields empty, or keep not "first"/"last": ValueError.
"""


def _norm(v):
    return v.strip().casefold() if isinstance(v, str) else v


def dedupe(records, key_fields, keep="first"):
    if not key_fields or keep not in ("first", "last"):
        raise ValueError("need key_fields and keep in ('first', 'last')")
    seen = {}
    for r in records:
        key = tuple(_norm(r.get(f)) for f in key_fields)
        if key in seen and keep == "first":
            continue
        seen[key] = r
    return list(seen.values())
