"""Plain-text standings."""


def standings(lb, k):
    """Lines like '1. alice 90' for the top k, using each player's own rank."""
    rows = lb.top(k)
    out = []
    rank = 0
    prev = None
    for i, (p, s) in enumerate(rows):
        if s != prev:
            rank = lb.rank(p)
            prev = s
        out.append(f"{rank}. {p} {s}")
    return out
