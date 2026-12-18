"""Build target graph."""


class UnknownTarget(KeyError):
    pass


class CycleError(ValueError):
    pass


class BuildGraph:
    def __init__(self):
        self._deps = {}
        self._rdeps = {}

    def add_target(self, name, deps=()):
        """Define (or redefine) a target. Deps may name targets defined later."""
        for old in self._deps.get(name, ()):
            s = self._rdeps.get(old)
            if s is not None:
                s.discard(name)
        deps = list(dict.fromkeys(deps))
        self._deps[name] = deps
        for d in deps:
            self._rdeps.setdefault(d, set()).add(name)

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
        return sorted(self._rdeps.get(name, ()))

    def _raw_deps(self, name):
        return self._deps[name]

    def _raw_dependents(self, name):
        return self._rdeps.get(name, ())
