"""On-call reports."""
from logparse import parse_lines
from windows import shortest_window


def tightest_by_service(lines, required):
    events = parse_lines(lines)
    groups = {}
    for e in events:
        groups.setdefault(e.service, []).append(e)
    out = {}
    for svc in sorted(groups):
        evs = groups[svc]
        w = shortest_window(evs, required)
        if w is not None:
            out[svc] = (evs[w[0]].ts, evs[w[1]].ts)
    return out
