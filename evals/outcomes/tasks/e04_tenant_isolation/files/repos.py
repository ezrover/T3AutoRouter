"""Repositories over Database tables."""
from errors import DuplicateName, NotFound


class ProjectRepo:
    def __init__(self, db):
        self.table = db.table("projects")
        self._names = {r["name"] for r in self.table.scan()}

    def create(self, name):
        if name in self._names:
            raise DuplicateName(name)
        self._names.add(name)
        return self.table.insert({"name": name})

    def get(self, project_id):
        row = self.table.get(project_id)
        if row is None:
            raise NotFound(project_id)
        return row

    def list(self):
        return self.table.scan()

    def delete(self, project_id):
        row = self.get(project_id)
        self._names.discard(row["name"])
        self.table.delete(project_id)


class TaskRepo:
    def __init__(self, db):
        self.table = db.table("tasks")

    def create(self, project_id, title):
        return self.table.insert({"project_id": project_id, "title": title, "done": False})

    def get(self, task_id):
        row = self.table.get(task_id)
        if row is None:
            raise NotFound(task_id)
        return row

    def list(self, project_id=None):
        rows = self.table.scan()
        if project_id is not None:
            rows = [r for r in rows if r["project_id"] == project_id]
        return rows

    def update(self, task_id, **fields):
        self.get(task_id)
        return self.table.update(task_id, **fields)

    def delete(self, task_id):
        self.get(task_id)
        self.table.delete(task_id)
