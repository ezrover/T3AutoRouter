import pytest
from db import Database
from errors import DuplicateName, NotFound
from services import ProjectService
import reports


def test_flow():
    db = Database()
    s = ProjectService(db)
    p = s.create_project("A")
    q = s.create_project("B")
    t = s.add_task(p["id"], "write")
    s.move_task(t["id"], q["id"])
    assert reports.open_task_counts(db) == {"A": 0, "B": 1}
    s.complete_task(t["id"])
    assert reports.open_task_counts(db) == {"A": 0, "B": 0}
    assert reports.find_tasks(db, "WRI") == ["write"]
    assert [e["action"] for e in s.audit.entries()][:2] == ["project.create", "project.create"]


def test_duplicate_and_missing():
    s = ProjectService(Database())
    s.create_project("A")
    with pytest.raises(DuplicateName):
        s.create_project("A")
    with pytest.raises(NotFound):
        s.add_task(99, "x")


def test_delete_cascades():
    db = Database()
    s = ProjectService(db)
    p = s.create_project("A")
    s.add_task(p["id"], "x")
    s.delete_project(p["id"])
    assert s.tasks.list() == []
    s.create_project("A")
