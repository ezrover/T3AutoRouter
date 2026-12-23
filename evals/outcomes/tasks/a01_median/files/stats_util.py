def median(values):
    """Return the median of a non-empty list of numbers."""
    n = len(values)
    if n == 0:
        raise ValueError("median of empty list")
    if n % 2:
        return values[n // 2]
    return (values[n // 2 - 1] + values[n // 2]) / 2
