"""Plain-text standings."""


def standings(lb, k):
    """Lines like '1. alice 90' for the top k, using each player's own rank."""
    return [f"{lb.rank(p)}. {p} {s}" for p, s in lb.top(k)]
