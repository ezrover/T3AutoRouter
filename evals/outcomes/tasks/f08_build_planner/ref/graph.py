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
from manifest import CycleError, MissingDependency


def closure(spec, targets, enabled):
    included, stack, missing = set(), list(targets), {}
    while stack:
        n = stack.pop()
        if n in included:
            continue
        included.add(n)
        deps, opt = spec[n]
        for d in deps:
            if d not in spec:
                missing.setdefault(d, []).append(n)
            else:
                stack.append(d)
        stack.extend(o for o in opt if o in enabled and o in spec)
    if missing:
        raise MissingDependency(missing)
    edges = {}
    for n in included:
        deps, opt = spec[n]
        edges[n] = tuple(sorted(set(deps) | {o for o in opt if o in enabled and o in spec}))
    return included, edges


def _scc_members(edges):
    """Nodes that lie on some cycle."""
    reach = {}
    for n in edges:
        seen, stack = set(), list(edges[n])
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack.extend(edges.get(x, ()))
        reach[n] = seen
    return sorted(n for n in edges if n in reach[n])


def find_cycle(edges):
    on = _scc_members(edges)
    if not on:
        return None
    start = on[0]

    def dfs(node, path, seen):
        for d in sorted(edges.get(node, ())):
            if d == start:
                return path + [start]
            if d in seen:
                continue
            seen.add(d)
            r = dfs(d, path + [d], seen)
            if r:
                return r
        return None

    return dfs(start, [start], {start})


def levels(edges, selected):
    selected = set(selected)
    depth = {}

    def d(n):
        if n not in depth:
            ns = [x for x in edges[n] if x in selected]
            depth[n] = 1 + max(map(d, ns)) if ns else 0
        return depth[n]

    out = {}
    for n in sorted(selected):
        out.setdefault(d(n), []).append(n)
    return [sorted(out[k]) for k in sorted(out)]


def dependents(edges, roots):
    sel = set(roots)
    changed = True
    while changed:
        changed = False
        for n, ds in edges.items():
            if n not in sel and any(x in sel for x in ds):
                sel.add(n)
                changed = True
    return sel
