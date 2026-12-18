"""Dependency graph: cell -> the cells it reads (deps) and the reverse map."""


class DepGraph:
    def __init__(self):
        self.deps = {}          # name -> list of dep names (ordered)
        self.dependents = {}    # name -> set of names that read it

    def set_deps(self, name, deps):
        """Replace the dependencies of `name` (a cell with no deps uses [])."""
        for d in self.deps.get(name, []):
            self.dependents.get(d, set()).discard(name)
        self.deps[name] = list(deps)
        for d in deps:
            self.dependents.setdefault(d, set()).add(name)

    def remove(self, name):
        """Forget `name` as a reader. Cells that read it keep their edge to it."""
        for d in self.deps.pop(name, []):
            self.dependents.get(d, set()).discard(name)

    def descendants(self, name):
        """All cells that depend on `name`, directly or indirectly (not itself)."""
        out, stack = set(), [name]
        while stack:
            for d in self.dependents.get(stack.pop(), ()):
                if d not in out:
                    out.add(d)
                    stack.append(d)
        return out

    def reaches(self, start, target):
        """True if `target` is reachable from `start` following deps edges
        (start == target counts)."""
        seen, stack = set(), [start]
        while stack:
            n = stack.pop()
            if n == target:
                return True
            if n in seen:
                continue
            seen.add(n)
            stack.extend(self.deps.get(n, []))
        return False
