"""Critical path length."""
from graph import UnknownTarget
from order import topo


def longest_chain(graph, target):
    """Number of targets on the longest dependency chain that starts at target
    (a target without deps has chain length 1). UnknownTarget / CycleError as
    for build_order."""
    if not graph.has(target):
        raise UnknownTarget(target)
    depth = {}
    for n in topo(graph, [target], tiebreak=False):
        depth[n] = 1 + max((depth[d] for d in graph._raw_deps(n)), default=0)
    return depth[target]
