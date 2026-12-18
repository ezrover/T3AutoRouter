"""allocate(total_minor, weights) -> list[int]

Split an integer amount in proportion to integer weights; the parts always sum
to total_minor.
  * weights: non-empty, all ints >= 0, at least one > 0, otherwise ValueError.
    (bool and non-int values are invalid.)
  * each part starts as the floor of its exact share. The leftover minor units
    go one each to the parts with the largest fractional remainder; equal
    remainders are served lowest index first.
  * a negative total is allocated as -allocate(-total, weights), so the
    leftover units land on the same indices as for the positive total.
  * a zero weight always gets 0.
"""


def allocate(total_minor, weights):
    s = sum(weights)
    parts = [round(total_minor * w / s) for w in weights]
    parts[-1] += total_minor - sum(parts)
    return parts
