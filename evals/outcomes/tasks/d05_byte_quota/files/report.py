"""usage_report(quotas) -> list of lines, one per quota, sorted by name:

    "<name>: <used> of <limit> (<pct>%)"

where used/limit are humanize() (decimal units) and pct is used*100/limit
rounded DOWN to a whole number (it may exceed 100).
"""
from fmt import humanize


def usage_report(quotas: dict):
    lines = []
    for name in sorted(quotas):
        q = quotas[name]
        pct = round(q.used / q.limit * 100)
        lines.append(f"{name}: {humanize(q.used)} of {humanize(q.limit)} ({pct}%)")
    return lines
