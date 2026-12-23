"""Package index: name -> list of versions (strings), some possibly yanked.
Yanked versions are never offered to the resolver."""


class Index:
    def __init__(self):
        self._pkgs = {}

    def add(self, name, version, yanked=False):
        self._pkgs.setdefault(name, []).append((version, yanked))

    def available(self, name):
        return [v for v, yanked in self._pkgs.get(name, []) if not yanked]
