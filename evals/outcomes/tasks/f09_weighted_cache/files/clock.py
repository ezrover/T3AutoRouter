"""A manual clock for the cache. FakeClock(start=0) is callable and returns the
current time; advance(dt) moves it forward (dt >= 0), set(t) jumps to t."""


class FakeClock:
    def __init__(self, start=0):
        self.t = start

    def __call__(self):
        return self.t

    def advance(self, dt):
        if dt < 0:
            raise ValueError("cannot go back")
        self.t += dt

    def set(self, t):
        self.t = t
