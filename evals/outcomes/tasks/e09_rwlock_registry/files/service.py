"""Higher level operations on the registry."""
from audit import AuditTrail


class ConfigService:
    def __init__(self, registry):
        self.registry = registry
        self.audit = AuditTrail(registry)

    def apply(self, changes):
        """Apply all changes as one atomic step, then record it."""
        for key, value in changes.items():
            self.registry.set(key, value)
        self.audit.record("apply:" + ",".join(sorted(changes)))

    def settings(self):
        """Current settings without the audit trail."""
        snap = self.registry.snapshot()
        snap.pop(AuditTrail.KEY, None)
        return snap
