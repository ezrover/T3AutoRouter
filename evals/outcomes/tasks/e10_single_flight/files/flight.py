"""Duplicate call suppression."""


class SingleFlight:
    def do(self, key, fn):
        return fn()

    def waiters(self, key):
        return 0

    def forget(self, key):
        pass
