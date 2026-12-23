"""Change history kept next to the settings."""


class AuditTrail:
    KEY = "_audit"

    def __init__(self, registry):
        self.registry = registry

    def record(self, message):
        self.registry.update(lambda d: d.setdefault(self.KEY, []).append(message))

    def entries(self):
        return list(self.registry.get(self.KEY, []))
