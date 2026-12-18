"""A small reactive spreadsheet.

set(name, value)         constant cell. Setting a cell to a value equal (==) to
                         its current constant value changes nothing.
define(name, deps, fn)   formula cell: value is fn(*[value of d for d in deps]).
                         Redefining replaces both deps and fn. If the new
                         definition would create a cycle (including a cell
                         listing itself) CycleError is raised and the sheet,
                         including the previous definition of `name`, is left
                         exactly as it was.
remove(name)             delete a cell (no-op if it does not exist). Cells that read it are kept; reading
                         them raises UndefinedCell(missing_name).
get(name)                value. UndefinedCell if name (or any cell it needs)
                         is not defined.

fn is called lazily and only when something it depends on, directly or
transitively, was set/defined/removed since its last successful computation.
A cell is computed at most once per such change, however many cells read it.
If fn raises, the exception propagates, nothing is cached for that cell, and
the next get() calls fn again.
"""
from errors import CycleError, UndefinedCell
from graph import DepGraph

_DIRTY = object()


class Sheet:
    def __init__(self):
        self.graph = DepGraph()
        self._kind = {}      # name -> ("const", value) | ("formula", fn)
        self._cache = {}     # name -> value or _DIRTY

    def _invalidate(self, name):
        self._cache[name] = _DIRTY
        for d in self.graph.descendants(name):
            self._cache[d] = _DIRTY

    def set(self, name, value):
        cur = self._kind.get(name)
        if cur is not None and cur[0] == "const" and cur[1] == value:
            return
        self.graph.remove(name)
        self.graph.set_deps(name, [])
        self._kind[name] = ("const", value)
        self._invalidate(name)

    def define(self, name, deps, fn):
        deps = list(deps)
        old = self.graph.deps.get(name)
        self.graph.set_deps(name, deps)
        if any(self.graph.reaches(d, name) for d in deps):
            if old is None:
                self.graph.remove(name)
            else:
                self.graph.set_deps(name, old)
            raise CycleError(name)
        self._kind[name] = ("formula", fn)
        self._invalidate(name)

    def remove(self, name):
        if name not in self._kind:
            return
        self._invalidate(name)
        self.graph.remove(name)
        del self._kind[name]
        self._cache.pop(name, None)

    def get(self, name):
        if name not in self._kind:
            raise UndefinedCell(name)
        cached = self._cache.get(name, _DIRTY)
        if cached is not _DIRTY:
            return cached
        kind, payload = self._kind[name]
        if kind == "const":
            value = payload
        else:
            value = payload(*[self.get(d) for d in self.graph.deps[name]])
        self._cache[name] = value
        return value
