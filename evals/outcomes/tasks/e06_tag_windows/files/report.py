"""On-call reports."""
from logparse import parse_lines
from windows import shortest_window


def tightest_by_service(lines, required):
    events = parse_lines(lines)
    services = []
    for e in events:
        if e.service not in services:
            services.append(e.service)
    out = {}
    for svc in sorted(services):
        evs = [e for e in events if e.service == svc]
        w = shortest_window(evs, required)
        if w is not None:
            out[svc] = (evs[w[0]].ts, evs[w[1]].ts)
    return out
