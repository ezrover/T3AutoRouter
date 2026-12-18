"""Append-only audit trail."""


class AuditLog:
    def __init__(self, db):
        self.table = db.table("audit")

    def record(self, action, **details):
        return self.table.insert({"action": action, "details": details})

    def entries(self):
        return self.table.scan()
