"""Which targets must be rebuilt when some targets change."""
from graph import UnknownTarget


def affected(graph, changed):
    """Set of the changed targets plus every defined target that depends on
    one of them, directly or transitively. UnknownTarget if a changed name
    is not defined."""
    result = set()

    def visit(name):
        if name in result:
            return
        result.add(name)
        for d in graph.dependents(name):
            visit(d)

    for name in changed:
        if not graph.has(name):
            raise UnknownTarget(name)
        visit(name)
    return result
