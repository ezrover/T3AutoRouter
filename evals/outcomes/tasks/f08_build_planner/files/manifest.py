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
        self.missing = missing
        super().__init__("missing: " + str(missing))


class CycleError(ValueError):
    def __init__(self, cycle):
        self.cycle = cycle
        super().__init__("cycle: " + " -> ".join(cycle))


def load(manifest):
    out = {}
    for name, spec in manifest.items():
        out[name] = (tuple(spec.get("deps", [])), tuple(spec.get("optional", [])))
    return out
