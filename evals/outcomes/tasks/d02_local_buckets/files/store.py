from tzparse import parse_offset


class EventLog:
    def __init__(self):
        self._events = []      # (ts, user, kind)
        self._offsets = {}     # user -> minutes east of UTC

    def set_timezone(self, user: str, offset_text: str):
        self._offsets[user] = parse_offset(offset_text)

    def offset_of(self, user: str) -> int:
        return self._offsets.get(user, 0)

    def add(self, ts: int, user: str, kind: str = "event"):
        self._events.append((ts, user, kind))

    def events_for(self, user: str):
        return [(ts, kind) for ts, u, kind in self._events if u == user]
