"""Append-only audit trail."""
from context import current_tenant


class AuditLog:
    def __init__(self, db):
        self.table = db.table("audit")

    def record(self, action, **details):
        return self.table.insert({"action": action, "details": details,
                                  "tenant": current_tenant()})

    def entries(self):
        return [r for r in self.table.scan() if r["tenant"] == current_tenant()]
