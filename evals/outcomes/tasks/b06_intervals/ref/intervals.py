def merge(intervals):
    items = []
    for s, e in intervals:
        if s > e:
            raise ValueError("start > end")
        items.append((s, e))
    items.sort()
    out = []
    for s, e in items:
        if out and s <= out[-1][1] + 1:
            if e > out[-1][1]:
                out[-1] = (out[-1][0], e)
        else:
            out.append((s, e))
    return out

def gaps(intervals, lo, hi):
    if lo > hi:
        raise ValueError("lo > hi")
    res = []
    cur = lo
    for s, e in merge(intervals):
        if e < cur:
            continue
        if s > hi:
            break
        if s > cur:
            res.append((cur, s - 1))
        cur = e + 1
        if cur > hi:
            break
    if cur <= hi:
        res.append((cur, hi))
    return res
