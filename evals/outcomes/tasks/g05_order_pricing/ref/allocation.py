"""Split an amount of cents across lines in proportion to weights (largest remainder).

allocate(total, weights) -> list of ints, one per weight, summing exactly to total.
  * weights: non-negative ints with a positive sum, else ValueError. total: int.
  * Each line first gets floor(total * w / sum(weights)) (exact integer math).
    The cents still unassigned go one each to the lines with the largest fractional
    remainder (remainder = total * w % sum(weights)); equal remainders go to the
    lower index first. A line with weight 0 always gets 0.
  * A negative total is allocated as -total and the shares negated.
Example: allocate(100, [1, 1, 1]) == [34, 33, 33]; allocate(5, [1, 1]) == [3, 2].
"""


def allocate(total, weights):
    if any(w < 0 for w in weights) or sum(weights) <= 0:
        raise ValueError("weights must be non-negative with a positive sum")
    if total < 0:
        return [-x for x in allocate(-total, weights)]
    s = sum(weights)
    shares = [total * w // s for w in weights]
    rems = [total * w % s for w in weights]
    left = total - sum(shares)
    order = sorted(range(len(weights)), key=lambda i: (-rems[i], i))
    for i in order[:left]:
        shares[i] += 1
    return shares
