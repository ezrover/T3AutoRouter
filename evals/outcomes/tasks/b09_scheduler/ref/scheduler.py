import heapq
import itertools


class Scheduler:
    def __init__(self):
        self.now = 0
        self._heap = []          # (time, seq, id)
        self._seq = itertools.count()
        self._ids = itertools.count(1)
        self._live = {}          # id -> (fn, interval)

    def _push(self, when, eid):
        heapq.heappush(self._heap, (when, next(self._seq), eid))

    def schedule(self, delay, fn):
        if delay < 0:
            raise ValueError("negative delay")
        eid = next(self._ids)
        self._live[eid] = (fn, None)
        self._push(self.now + delay, eid)
        return eid

    def every(self, interval, fn, first_delay=None):
        if interval <= 0:
            raise ValueError("interval must be positive")
        first = interval if first_delay is None else first_delay
        if first < 0:
            raise ValueError("negative delay")
        eid = next(self._ids)
        self._live[eid] = (fn, interval)
        self._push(self.now + first, eid)
        return eid

    def cancel(self, eid):
        return self._live.pop(eid, None) is not None

    def run_until(self, t):
        if t < self.now:
            raise ValueError("cannot go back in time")
        while self._heap and self._heap[0][0] <= t:
            when, _, eid = heapq.heappop(self._heap)
            entry = self._live.get(eid)
            if entry is None:
                continue
            fn, interval = entry
            self.now = when
            if interval is None:
                del self._live[eid]
            fn()
            if interval is not None and eid in self._live:
                self._push(when + interval, eid)
        self.now = t
