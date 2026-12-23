def median(values):
    """Return the median of a non-empty list of numbers."""
    n = len(values)
    if n == 0:
        raise ValueError("median of empty list")
    s = sorted(values)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2
