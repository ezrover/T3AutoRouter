import heapq
import itertools


class Scheduler:
    def __init__(self):
        self.now = 0
        self._heap = []
        self._ids = itertools.count(1)
        self._cancelled = set()

    def schedule(self, delay, fn):
        eid = next(self._ids)
        heapq.heappush(self._heap, (self.now + delay, fn, eid, None))
        return eid

    def every(self, interval, fn, first_delay=None):
        eid = next(self._ids)
        first = interval if first_delay is None else first_delay
        heapq.heappush(self._heap, (self.now + first, fn, eid, interval))
        return eid

    def cancel(self, eid):
        self._cancelled.add(eid)
        return True

    def run_until(self, t):
        self.now = t
        while self._heap and self._heap[0][0] < t:
            when, fn, eid, interval = heapq.heappop(self._heap)
            if eid in self._cancelled:
                continue
            fn()
            if interval:
                heapq.heappush(self._heap, (self.now + interval, fn, eid, interval))
