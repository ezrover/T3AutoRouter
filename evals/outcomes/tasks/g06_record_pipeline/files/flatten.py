"""Flatten nested dict/list data into path keys, and back.

flatten(obj) -> dict
  obj must be a dict or a list (anything else: ValueError). The result maps a path to
  a leaf value. Path syntax: dict keys joined with "."; list items as "[i]" appended
  directly to the path (no dot): {"a": {"b": [1, {"c": 2}]}} -> {"a.b[0]": 1,
  "a.b[1].c": 2}. A top-level list gives paths like "[0]", "[1].x".
  Leaves are every value that is not a non-empty dict or non-empty list; an empty dict
  or empty list is itself a leaf ({"a": {}} -> {"a": {}}). Flattening an empty
  top-level dict or list gives {}.
  A dict key must be a non-empty str without ".", "[" or "]", else ValueError.
  Path order follows the data (dict insertion order, list order).

unflatten(flat) -> dict or list
  The inverse. The root is a list if the first path starts with "[", otherwise a dict;
  {} gives {}. ValueError for: a malformed path (empty, "a..b", "a.", ".a", "a[x]",
  "a[01]", "a[-1]", "a[1", unmatched brackets, a key containing a stray bracket); a
  list whose indexes are not exactly 0..n-1; a path used both as a leaf and as the
  prefix of another path; paths that make the same node both a dict and a list;
  a root that would be both a dict and a list.
  Leaf values are used as is (including {} and []).
"""


def flatten(obj):
    raise NotImplementedError


def unflatten(flat):
    raise NotImplementedError
