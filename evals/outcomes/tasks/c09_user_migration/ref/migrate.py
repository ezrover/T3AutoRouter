import copy
import json
import os
import tempfile
from datetime import datetime


def _created(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip(), "%m/%d/%Y").strftime("%Y-%m-%d")
    except ValueError:
        return None


def _tags(value):
    if not value or not isinstance(value, str):
        return []
    out = []
    for t in value.split(","):
        t = t.strip()
        if t and t not in out:
            out.append(t)
    return out


def migrate(doc):
    version = doc.get("version") if isinstance(doc, dict) else None
    if version == 2:
        return copy.deepcopy(doc)
    if version != 1:
        raise ValueError(f"unsupported version: {version!r}")
    users, seen = [], set()
    for u in doc.get("users") or []:
        email = (u.get("email") or "").strip().lower()
        if email:
            if email in seen:
                continue
            seen.add(email)
        parts = (u.get("name") or "").split()
        if len(parts) <= 1:
            first, last = (parts[0] if parts else ""), ""
        else:
            first, last = " ".join(parts[:-1]), parts[-1]
        users.append({
            "id": len(users) + 1,
            "first_name": first,
            "last_name": last,
            "email": email,
            "tags": _tags(u.get("tags")),
            "created": _created(u.get("created")),
        })
    result = {k: copy.deepcopy(v) for k, v in doc.items() if k not in ("version", "users")}
    result["version"] = 2
    result["users"] = users
    return result


def migrate_file(src_path, dst_path):
    with open(src_path) as f:
        doc = json.load(f)
    result = migrate(doc)
    d = os.path.dirname(os.path.abspath(dst_path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".mig-")
    try:
        with os.fdopen(fd, "w") as out:
            json.dump(result, out, indent=2)
            out.write("\n")
        os.replace(tmp, dst_path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return len(result["users"])
