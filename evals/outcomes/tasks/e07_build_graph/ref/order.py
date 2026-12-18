"""Build ordering."""
import heapq

from graph import CycleError, UnknownTarget


def closure(graph, targets):
    """The targets plus all their transitive dependencies (UnknownTarget if any
    name involved is not defined)."""
    seen = set()
    stack = []
    for t in targets:
        if not graph.has(t):
            raise UnknownTarget(t)
        if t not in seen:
            seen.add(t)
            stack.append(t)
    while stack:
        n = stack.pop()
        for d in graph._raw_deps(n):
            if d not in seen:
                if not graph.has(d):
                    raise UnknownTarget(d)
                seen.add(d)
                stack.append(d)
    return seen


def topo(graph, targets, tiebreak=True):
    nodes = closure(graph, targets)
    indeg = {n: len(graph._raw_deps(n)) for n in nodes}
    ready = [n for n, k in indeg.items() if k == 0]
    if tiebreak:
        heapq.heapify(ready)
    out = []
    while ready:
        n = heapq.heappop(ready) if tiebreak else ready.pop()
        out.append(n)
        for d in graph._raw_dependents(n):
            if d in indeg:
                indeg[d] -= 1
                if indeg[d] == 0:
                    if tiebreak:
                        heapq.heappush(ready, d)
                    else:
                        ready.append(d)
    if len(out) < len(nodes):
        raise CycleError("cycle among " + ", ".join(sorted(set(nodes) - set(out))))
    return out


def build_order(graph, targets):
    """List of the requested targets and everything they depend on, every
    target after all its dependencies. Among the targets that are ready, the
    lexicographically smallest goes first. CycleError if the involved targets
    contain a cycle."""
    return topo(graph, targets)
