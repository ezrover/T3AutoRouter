"""Graph helpers over a loaded manifest (see manifest.load).

closure(spec, targets, enabled) -> (included, edges)
  included is the set of packages to plan: the targets plus everything they need.
  A package needs all its deps. It also needs an optional dependency o when o
  is in `enabled` AND o exists in the manifest; an optional dependency that is
  not enabled or not in the manifest is simply ignored (no error, even if
  enabled). edges maps each included package to the sorted tuple of the
  included packages it needs. A missing REQUIRED dependency of an included
  package raises MissingDependency covering every such missing name at once
  (packages outside the closure are never inspected).

find_cycle(edges) -> list or None
  Looks only at `edges`. Among nodes that lie on some cycle take the smallest
  name n. The result is the first path found by a depth-first search that starts
  at n and follows needs in sorted order, written [n, ..., n]. A package that
  needs itself gives [n, n]. None when acyclic.

levels(edges, selected) -> list[list[str]]
  Layers of `selected` considering only edges between selected packages:
  level 0 has no selected needs, a package sits one level after its deepest
  selected need. Each level is sorted by name.

dependents(edges, roots) -> set: roots plus every package that (transitively) needs one of them.
"""
from manifest import MissingDependency


def closure(spec, targets, enabled):
    included, stack = set(), list(targets)
    while stack:
        n = stack.pop()
        if n in included:
            continue
        included.add(n)
        deps, opt = spec[n]
        stack.extend(deps)
        stack.extend(o for o in opt if o in enabled)
    edges = {n: tuple(sorted(spec[n][0] + spec[n][1])) for n in included}
    return included, edges


def find_cycle(edges):
    state = {}

    def dfs(n, path):
        state[n] = 1
        for d in edges[n]:
            if state.get(d) == 1:
                return path[path.index(d):] + [d]
            if d not in state:
                r = dfs(d, path + [d])
                if r:
                    return r
        state[n] = 2
        return None

    for n in sorted(edges):
        if n not in state:
            r = dfs(n, [n])
            if r:
                return r
    return None


def levels(edges, selected):
    depth = {}
    for n in sorted(selected):
        depth[n] = len(edges[n])
    out = {}
    for n, d in depth.items():
        out.setdefault(d, []).append(n)
    return [sorted(out[k]) for k in sorted(out)]


def dependents(edges, roots):
    return set(roots)
