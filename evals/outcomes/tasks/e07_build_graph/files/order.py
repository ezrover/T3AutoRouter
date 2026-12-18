"""Build ordering."""
import heapq

from graph import CycleError, UnknownTarget


def closure(graph, targets):
    """The targets plus all their transitive dependencies (UnknownTarget if any
    name involved is not defined)."""
    seen = set()

    def visit(name):
        if name in seen:
            return
        if not graph.has(name):
            raise UnknownTarget(name)
        seen.add(name)
        for d in graph.deps(name):
            visit(d)

    for t in targets:
        visit(t)
    return seen


def build_order(graph, targets):
    """List of the requested targets and everything they depend on, every
    target after all its dependencies. Among the targets that are ready, the
    lexicographically smallest goes first. CycleError if the involved targets
    contain a cycle."""
    remaining = closure(graph, targets)
    done = set()
    out = []
    while remaining:
        ready = sorted(n for n in remaining if all(d in done for d in graph.deps(n)))
        if not ready:
            raise CycleError("cycle among " + ", ".join(sorted(remaining)))
        n = ready[0]
        remaining.discard(n)
        done.add(n)
        out.append(n)
    return out
