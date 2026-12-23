"""Critical path length."""
from graph import CycleError, UnknownTarget


def longest_chain(graph, target):
    """Number of targets on the longest dependency chain that starts at target
    (a target without deps has chain length 1). UnknownTarget / CycleError as
    for build_order."""
    on_path = set()

    def depth(name):
        if not graph.has(name):
            raise UnknownTarget(name)
        if name in on_path:
            raise CycleError(name)
        on_path.add(name)
        best = 1 + max((depth(d) for d in graph.deps(name)), default=0)
        on_path.discard(name)
        return best

    return depth(target)
