"""Build target graph."""


class UnknownTarget(KeyError):
    pass


class CycleError(ValueError):
    pass


class BuildGraph:
    def __init__(self):
        self._deps = {}

    def add_target(self, name, deps=()):
        """Define (or redefine) a target. Deps may name targets defined later."""
        self._deps[name] = list(dict.fromkeys(deps))

    def has(self, name):
        return name in self._deps

    def targets(self):
        return sorted(self._deps)

    def deps(self, name):
        """Direct dependencies, in declaration order (duplicates removed)."""
        try:
            return list(self._deps[name])
        except KeyError:
            raise UnknownTarget(name)

    def dependents(self, name):
        """Defined targets that directly depend on name, sorted."""
        return sorted(t for t, ds in self._deps.items() if name in ds)
