"""Read-only reports. These read the tables directly for speed."""


def open_task_counts(db):
    """{project name: number of tasks not done}, including projects with 0."""
    names = {p["id"]: p["name"] for p in db.table("projects").scan()}
    counts = {name: 0 for name in names.values()}
    for t in db.table("tasks").scan():
        if not t["done"] and t["project_id"] in names:
            counts[names[t["project_id"]]] += 1
    return counts


def find_tasks(db, text):
    """Titles containing text (case-insensitive), ordered by task id."""
    text = text.lower()
    return [t["title"] for t in db.table("tasks").scan() if text in t["title"].lower()]
