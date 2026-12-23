def median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        raise ValueError("median of empty list")
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2
