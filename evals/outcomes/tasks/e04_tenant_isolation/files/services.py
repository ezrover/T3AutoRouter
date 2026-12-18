"""Business operations."""
from audit import AuditLog
from repos import ProjectRepo, TaskRepo


class ProjectService:
    def __init__(self, db):
        self.projects = ProjectRepo(db)
        self.tasks = TaskRepo(db)
        self.audit = AuditLog(db)

    def create_project(self, name):
        p = self.projects.create(name)
        self.audit.record("project.create", project_id=p["id"])
        return p

    def add_task(self, project_id, title):
        self.projects.get(project_id)
        t = self.tasks.create(project_id, title)
        self.audit.record("task.add", task_id=t["id"])
        return t

    def move_task(self, task_id, project_id):
        self.tasks.get(task_id)
        self.projects.get(project_id)
        t = self.tasks.update(task_id, project_id=project_id)
        self.audit.record("task.move", task_id=task_id, project_id=project_id)
        return t

    def complete_task(self, task_id):
        t = self.tasks.update(task_id, done=True)
        self.audit.record("task.complete", task_id=task_id)
        return t

    def delete_project(self, project_id):
        self.projects.get(project_id)
        for t in self.tasks.list(project_id):
            self.tasks.delete(t["id"])
        self.projects.delete(project_id)
        self.audit.record("project.delete", project_id=project_id)
