"""Request handlers. `params` mirrors a parsed query string (str -> str)."""
import base64
import json

from serializers import item_to_dict

SORTS = ("id", "name", "price")


def get_item(store, item_id):
    item = store.get(item_id)
    if item is None:
        raise KeyError(item_id)
    return item_to_dict(item)


def _int(params, key, default=None):
    if key not in params:
        return default
    try:
        return int(params[key])
    except (TypeError, ValueError):
        raise ValueError("invalid " + key)


def _sort_value(item, field):
    return {"id": item.id, "name": item.name, "price": item.price_cents}[field]


def _encode(sort, value, item_id):
    raw = json.dumps([sort, value, item_id]).encode()
    return base64.urlsafe_b64encode(raw).decode()


def _decode(cursor, sort):
    try:
        sort_c, value, item_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
    except Exception:
        raise ValueError("invalid cursor")
    if sort_c != sort or not isinstance(item_id, int):
        raise ValueError("invalid cursor")
    return value, item_id


def list_items(store, params):
    limit = _int(params, "limit", 20)
    if not 1 <= limit <= 100:
        raise ValueError("invalid limit")
    sort = params.get("sort", "id")
    desc = sort.startswith("-")
    field = sort[1:] if desc else sort
    if field not in SORTS:
        raise ValueError("invalid sort")
    canon = ("-" if desc else "") + field
    lo = _int(params, "min_price")
    hi = _int(params, "max_price")
    tags = params.get("tag", [])
    if isinstance(tags, str):
        tags = [tags]
    q = params.get("q")
    q = q.lower() if q is not None else None
    cat = params.get("category")

    rows = []
    for it in store.all():
        if cat is not None and it.category != cat:
            continue
        if lo is not None and it.price_cents < lo:
            continue
        if hi is not None and it.price_cents > hi:
            continue
        if q is not None and q not in it.name.lower():
            continue
        if not all(t in it.tags for t in tags):
            continue
        rows.append(((_sort_value(it, field), it.id), it))
    rows.sort(key=lambda r: r[0], reverse=desc)

    if "cursor" in params and params["cursor"] is not None:
        v, i = _decode(params["cursor"], canon)
        pos = (v, i)
        try:
            if desc:
                rows = [r for r in rows if r[0] < pos]
            else:
                rows = [r for r in rows if r[0] > pos]
        except TypeError:
            raise ValueError("invalid cursor")

    page = rows[:limit]
    nxt = None
    if len(rows) > limit:
        (v, i), _ = page[-1]
        nxt = _encode(canon, v, i)
    return {"items": [item_to_dict(it) for _, it in page], "next_cursor": nxt}
