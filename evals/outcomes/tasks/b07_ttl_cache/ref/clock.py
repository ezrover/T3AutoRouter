class FakeClock:
    def __init__(self, start=0):
        self._t = start

    def now(self):
        return self._t

    def advance(self, dt):
        self._t += dt
