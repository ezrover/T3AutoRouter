import threading
import pytest
from context import use_tenant
from db import Database
from errors import DuplicateName, NotFound
from services import ProjectService
import reports


def two():
    db = Database()
    s = ProjectService(db)
    with use_tenant("a"):
        pa = s.create_project("Roadmap")
        ta = s.add_task(pa["id"], "alpha task")
    with use_tenant("b"):
        pb = s.create_project("Roadmap")
        tb = s.add_task(pb["id"], "beta task")
    return db, s, pa, ta, pb, tb


def test_same_name_across_tenants_but_not_within():
    db, s, *_ = two()
    with use_tenant("a"):
        with pytest.raises(DuplicateName):
            s.create_project("Roadmap")
    with use_tenant("c"):
        s.create_project("Roadmap")
    s.create_project("Roadmap")  # None partition


def test_name_freed_only_in_own_tenant_after_delete():
    db, s, pa, ta, pb, tb = two()
    with use_tenant("a"):
        s.delete_project(pa["id"])
        s.create_project("Roadmap")
    with use_tenant("b"):
        with pytest.raises(DuplicateName):
            s.create_project("Roadmap")


def test_rows_stamped_and_ids_shared_counter():
    db, s, pa, ta, pb, tb = two()
    assert pa["tenant"] == "a" and pb["tenant"] == "b"
    assert ta["tenant"] == "a"
    assert pb["id"] == pa["id"] + 1
    with use_tenant("a"):
        assert all(e["tenant"] == "a" for e in s.audit.entries())


def test_foreign_ids_are_notfound():
    db, s, pa, ta, pb, tb = two()
    with use_tenant("a"):
        with pytest.raises(NotFound):
            s.projects.get(pb["id"])
        with pytest.raises(NotFound):
            s.tasks.get(tb["id"])
        with pytest.raises(NotFound):
            s.add_task(pb["id"], "x")
        with pytest.raises(NotFound):
            s.complete_task(tb["id"])
        with pytest.raises(NotFound):
            s.delete_project(pb["id"])
        with pytest.raises(NotFound):
            s.move_task(tb["id"], pa["id"])
        with pytest.raises(NotFound):
            s.move_task(ta["id"], pb["id"])
        with pytest.raises(NotFound):
            s.tasks.delete(tb["id"])
        assert s.tasks.list(pb["id"]) == []
    with use_tenant("b"):
        t = s.tasks.get(tb["id"])
        assert not t["done"] and t["project_id"] == pb["id"]
        assert [x["title"] for x in s.tasks.list()] == ["beta task"]
        assert s.projects.get(pb["id"])["name"] == "Roadmap"
    with use_tenant("a"):
        assert s.tasks.get(ta["id"])["project_id"] == pa["id"]


def test_no_audit_for_failed_cross_tenant_ops():
    db, s, pa, ta, pb, tb = two()
    with use_tenant("a"):
        n = len(s.audit.entries())
        with pytest.raises(NotFound):
            s.move_task(ta["id"], pb["id"])
        assert len(s.audit.entries()) == n


def test_audit_isolated():
    db, s, pa, ta, pb, tb = two()
    s.create_project("None-only")
    with use_tenant("a"):
        assert [e["action"] for e in s.audit.entries()] == ["project.create", "task.add"]
    with use_tenant("b"):
        assert [e["action"] for e in s.audit.entries()] == ["project.create", "task.add"]
    assert [e["action"] for e in s.audit.entries()] == ["project.create"]


def test_reports_isolated():
    db, s, pa, ta, pb, tb = two()
    with use_tenant("a"):
        s.add_task(pa["id"], "another")
        assert reports.open_task_counts(db) == {"Roadmap": 2}
        assert reports.find_tasks(db, "task") == ["alpha task"]
        assert reports.find_tasks(db, "beta") == []
    with use_tenant("b"):
        s.complete_task(tb["id"])
        assert reports.open_task_counts(db) == {"Roadmap": 0}
    assert reports.open_task_counts(db) == {}
    assert reports.find_tasks(db, "a") == []


def test_cascade_delete_only_own_tasks():
    db, s, pa, ta, pb, tb = two()
    with use_tenant("a"):
        s.delete_project(pa["id"])
        assert s.tasks.list() == []
    with use_tenant("b"):
        assert len(s.tasks.list()) == 1


def test_fresh_service_objects_share_isolation():
    db, s, pa, ta, pb, tb = two()
    s2 = ProjectService(db)
    with use_tenant("a"):
        with pytest.raises(DuplicateName):
            s2.create_project("Roadmap")
    with use_tenant("b"):
        assert [p["id"] for p in s2.projects.list()] == [pb["id"]]


def test_nested_and_thread_context():
    db, s, pa, ta, pb, tb = two()
    out = {}

    def work():
        with use_tenant("b"):
            out["b"] = [p["id"] for p in s.projects.list()]

    with use_tenant("a"):
        th = threading.Thread(target=work)
        th.start(); th.join()
        with use_tenant("b"):
            inner = [p["id"] for p in s.projects.list()]
        outer = [p["id"] for p in s.projects.list()]
    assert out["b"] == inner == [pb["id"]] and outer == [pa["id"]]
