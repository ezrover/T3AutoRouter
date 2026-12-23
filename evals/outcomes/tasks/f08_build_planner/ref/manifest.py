"""Package manifests and the planner's error types.

A manifest is {name: {"deps": [names], "optional": [names]}}; both keys are
optional. Names are non-empty strings. load(manifest) validates it and returns
{name: (deps, optional)} where deps and optional are sorted tuples without
duplicates. Anything malformed (not a dict, a non-string or empty name, a spec
that is not a dict, an unknown key, a deps/optional value that is not a list of
non-empty strings) raises ValueError("bad manifest: ...").

MissingDependency (a ValueError): a required dependency of a package that is
being planned is absent from the manifest. .missing maps each missing name to
the sorted list of planned packages that need it; str() is
"missing: x (needed by a, b); y (needed by c)" with names sorted.

CycleError (a ValueError): .cycle is the list of names around the cycle, first
name repeated at the end, e.g. ["a", "b", "a"]; str() is "cycle: a -> b -> a".
"""


class MissingDependency(ValueError):
    def __init__(self, missing):
        self.missing = {k: sorted(v) for k, v in sorted(missing.items())}
        super().__init__("missing: " + "; ".join(
            f"{k} (needed by {', '.join(v)})" for k, v in self.missing.items()))


class CycleError(ValueError):
    def __init__(self, cycle):
        self.cycle = cycle
        super().__init__("cycle: " + " -> ".join(cycle))


def _names(v, what):
    if not isinstance(v, list) or any(not isinstance(x, str) or not x for x in v):
        raise ValueError(f"bad manifest: {what} must be a list of non-empty strings")
    return tuple(sorted(set(v)))


def load(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("bad manifest: not a dict")
    out = {}
    for name, spec in manifest.items():
        if not isinstance(name, str) or not name:
            raise ValueError("bad manifest: bad package name")
        if not isinstance(spec, dict):
            raise ValueError(f"bad manifest: {name} is not a dict")
        extra = set(spec) - {"deps", "optional"}
        if extra:
            raise ValueError(f"bad manifest: unknown key {sorted(extra)[0]}")
        out[name] = (_names(spec.get("deps", []), name + ".deps"), _names(spec.get("optional", []), name + ".optional"))
    return out
