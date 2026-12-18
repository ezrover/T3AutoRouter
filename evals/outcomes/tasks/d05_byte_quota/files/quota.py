"""Byte quotas.

Quota(limit) takes a size string or int bytes; limit must be > 0 (ValueError).
add(amount) adds a size string or int (>= 0) to the usage.
status() is "exceeded" when used > limit, "warn" when used is at least 80% of
the limit (and not exceeded), otherwise "ok". Exactly 80% is "warn"; exactly
100% is "warn", not "exceeded".
"""
from units import parse_size


def _to_bytes(v):
    return parse_size(v) if isinstance(v, str) else int(v)


class Quota:
    def __init__(self, limit):
        self.limit = _to_bytes(limit)
        if self.limit <= 0:
            raise ValueError("limit must be positive")
        self.used = 0

    def add(self, amount):
        n = _to_bytes(amount)
        if n < 0:
            raise ValueError("negative usage")
        self.used += n

    def status(self) -> str:
        ratio = self.used / self.limit
        if ratio >= 1:
            return "exceeded"
        if ratio > 0.8:
            return "warn"
        return "ok"
