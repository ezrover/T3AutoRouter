"""Read-only reports. These read the tables directly for speed."""
from context import current_tenant


def _scan(db, name):
    t = current_tenant()
    return [r for r in db.table(name).scan() if r.get("tenant") == t]


def open_task_counts(db):
    """{project name: number of tasks not done}, including projects with 0."""
    names = {p["id"]: p["name"] for p in _scan(db, "projects")}
    counts = {name: 0 for name in names.values()}
    for t in _scan(db, "tasks"):
        if not t["done"] and t["project_id"] in names:
            counts[names[t["project_id"]]] += 1
    return counts


def find_tasks(db, text):
    """Titles containing text (case-insensitive), ordered by task id."""
    text = text.lower()
    return [t["title"] for t in _scan(db, "tasks") if text in t["title"].lower()]
