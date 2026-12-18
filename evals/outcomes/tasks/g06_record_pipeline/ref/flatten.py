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


import re

_TOKEN = re.compile(r"\[(0|[1-9][0-9]*)\]|([^.\[\]]+)")


def flatten(obj):
    if not isinstance(obj, (dict, list)):
        raise ValueError("obj must be a dict or list")
    out = {}

    def walk(node, path):
        if isinstance(node, dict) and node:
            for k, v in node.items():
                if not isinstance(k, str) or not k or any(c in k for c in ".[]"):
                    raise ValueError(f"bad key {k!r}")
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(node, list) and node:
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")
        elif path:
            out[path] = node

    walk(obj, "")
    return out


def _tokens(path):
    pos, toks = 0, []
    while pos < len(path):
        if path[pos] == ".":
            if not toks:
                raise ValueError(f"bad path {path!r}")
            m = _TOKEN.match(path, pos + 1)
            if not m or m.group(2) is None:
                raise ValueError(f"bad path {path!r}")
        else:
            m = _TOKEN.match(path, pos)
            if not m or (m.group(2) is not None and toks):
                raise ValueError(f"bad path {path!r}")
        pos = m.end()
        toks.append(("i", int(m.group(1))) if m.group(1) is not None else ("k", m.group(2)))
    if not toks:
        raise ValueError(f"bad path {path!r}")
    return toks


def unflatten(flat):
    if not flat:
        return {}
    rootkind = None
    LEAF = object()
    tree = {}          # node: ("d"|"l", {key: child}) or (LEAF, value)
    for path, value in flat.items():
        toks = _tokens(path)
        node = tree
        for depth, (kind, key) in enumerate(toks):
            if depth == 0:
                if rootkind is None:
                    rootkind = kind
                elif rootkind != kind:
                    raise ValueError("root is both dict and list")
            last = depth == len(toks) - 1
            if last:
                if key in node:
                    raise ValueError(f"path used twice: {path!r}")
                node[key] = (LEAF, value)
            else:
                nxt = toks[depth + 1][0]
                child = node.get(key)
                if child is None:
                    child = (nxt, {})
                    node[key] = child
                elif child[0] is LEAF:
                    raise ValueError(f"{path!r} extends a leaf")
                elif child[0] != nxt:
                    raise ValueError(f"{path!r} mixes dict and list")
                node = child[1]
    def build(kind, children):
        if kind == "k":
            return {k: val(c) for k, c in children.items()}
        if sorted(children) != list(range(len(children))):
            raise ValueError("list indexes must be 0..n-1")
        return [val(children[i]) for i in range(len(children))]

    def val(entry):
        if entry[0] is LEAF:
            return entry[1]
        return build(entry[0], entry[1])

    return build(rootkind, tree)
