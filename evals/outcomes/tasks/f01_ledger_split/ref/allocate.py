"""allocate: largest-remainder split (see starter docstring)."""


def allocate(total_minor, weights):
    if not weights or any(type(w) is not int or w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("bad weights")
    if total_minor < 0:
        return [-p for p in allocate(-total_minor, weights)]
    s = sum(weights)
    parts = [total_minor * w // s for w in weights]
    rem = [(total_minor * w % s, i) for i, w in enumerate(weights)]
    left = total_minor - sum(parts)
    for _, i in sorted(rem, key=lambda t: (-t[0], t[1]))[:left]:
        parts[i] += 1
    return parts
