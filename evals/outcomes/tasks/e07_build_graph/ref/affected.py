"""Which targets must be rebuilt when some targets change."""
from graph import UnknownTarget


def affected(graph, changed):
    """Set of the changed targets plus every defined target that depends on
    one of them, directly or transitively. UnknownTarget if a changed name
    is not defined."""
    result = set()
    stack = []
    for name in changed:
        if not graph.has(name):
            raise UnknownTarget(name)
        if name not in result:
            result.add(name)
            stack.append(name)
    while stack:
        n = stack.pop()
        for d in graph._raw_dependents(n):
            if d not in result:
                result.add(d)
                stack.append(d)
    return result
