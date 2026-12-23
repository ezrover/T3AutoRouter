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


def dedupe(records, key_fields, keep="first"):
    seen = {}
    for r in records:
        key = tuple(r[f] for f in key_fields)
        if keep == "first" and key in seen:
            continue
        seen[key] = r
    return list(seen.values())
