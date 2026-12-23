import json


def migrate(doc):
    if doc.get("version") == 2:
        return doc
    users = []
    for i, u in enumerate(doc["users"], 1):
        parts = u["name"].split()
        users.append({
            "id": i,
            "first_name": " ".join(parts[:-1]),
            "last_name": parts[-1],
            "email": u["email"].lower(),
            "tags": u["tags"].split(","),
            "created": u["created"],
        })
    return {"version": 2, "users": users}


def migrate_file(src_path, dst_path):
    with open(dst_path, "w") as out:
        with open(src_path) as f:
            doc = json.load(f)
        result = migrate(doc)
        json.dump(result, out)
    return len(result["users"])
