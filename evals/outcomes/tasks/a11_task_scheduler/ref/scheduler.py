def _validate(tasks):
    for name, t in tasks.items():
        d = t.get("duration")
        if type(d) is not int or d <= 0:
            raise ValueError("bad duration for %s" % name)
        for dep in t.get("deps", []):
            if dep not in tasks:
                raise ValueError("unknown dependency %s" % dep)
            if dep == name:
                raise ValueError("self dependency")
    state = {}

    def visit(n):
        if state.get(n) == 2:
            return
        if state.get(n) == 1:
            raise ValueError("cycle")
        state[n] = 1
        for dep in tasks[n].get("deps", []):
            visit(dep)
        state[n] = 2

    import sys
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old, len(tasks) * 3 + 100))
    try:
        for n in tasks:
            visit(n)
    finally:
        sys.setrecursionlimit(old)


def schedule(tasks, workers):
    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be >= 1")
    _validate(tasks)
    result = {}
    free_at = [0] * workers          # time each worker becomes free
    remaining = set(tasks)
    t = 0
    while remaining:
        ready = [n for n in remaining
                 if all(d in result and result[d][1] <= t for d in tasks[n].get("deps", []))]
        ready.sort(key=lambda n: (-tasks[n].get("priority", 0), n))
        for n in ready:
            idle = [w for w in range(workers) if free_at[w] <= t]
            if not idle:
                break
            w = idle[0]
            end = t + tasks[n]["duration"]
            result[n] = (t, end, w)
            free_at[w] = end
            remaining.discard(n)
        if not remaining:
            break
        ends = [e for (_, e, _) in result.values() if e > t]
        t = min(ends)
    return result


def makespan(result):
    return max((e for (_, e, _) in result.values()), default=0)


def critical_path(tasks):
    _validate(tasks)
    if not tasks:
        return (0, [])
    succ = {n: [] for n in tasks}
    for n, t in tasks.items():
        for d in t.get("deps", []):
            succ[d].append(n)
    memo = {}

    def best(n):
        if n in memo:
            return memo[n]
        cands = [best(s) for s in succ[n]]
        dur = tasks[n]["duration"]
        if not cands:
            r = (dur, [n])
        else:
            r = min(((dur + L, [n] + p) for L, p in cands), key=lambda x: (-x[0], x[1]))
        memo[n] = r
        return r

    import sys
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old, len(tasks) * 3 + 100))
    try:
        res = min((best(n) for n in tasks), key=lambda x: (-x[0], x[1]))
    finally:
        sys.setrecursionlimit(old)
    return res
