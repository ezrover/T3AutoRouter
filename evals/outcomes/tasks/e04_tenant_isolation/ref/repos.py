"""Repositories over Database tables."""
from context import current_tenant
from errors import DuplicateName, NotFound


def _mine(row):
    return row is not None and row.get("tenant") == current_tenant()


class ProjectRepo:
    def __init__(self, db):
        self.table = db.table("projects")

    def create(self, name):
        if any(r["name"] == name for r in self.list()):
            raise DuplicateName(name)
        return self.table.insert({"name": name, "tenant": current_tenant()})

    def get(self, project_id):
        row = self.table.get(project_id)
        if not _mine(row):
            raise NotFound(project_id)
        return row

    def list(self):
        return [r for r in self.table.scan() if _mine(r)]

    def delete(self, project_id):
        self.get(project_id)
        self.table.delete(project_id)


class TaskRepo:
    def __init__(self, db):
        self.table = db.table("tasks")

    def create(self, project_id, title):
        return self.table.insert({"project_id": project_id, "title": title, "done": False,
                                  "tenant": current_tenant()})

    def get(self, task_id):
        row = self.table.get(task_id)
        if not _mine(row):
            raise NotFound(task_id)
        return row

    def list(self, project_id=None):
        rows = [r for r in self.table.scan() if _mine(r)]
        if project_id is not None:
            rows = [r for r in rows if r["project_id"] == project_id]
        return rows

    def update(self, task_id, **fields):
        self.get(task_id)
        return self.table.update(task_id, **fields)

    def delete(self, task_id):
        self.get(task_id)
        self.table.delete(task_id)
