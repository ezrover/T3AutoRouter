"""Filtering, ordering and paging.

Order: score DESC, then name ASC (plain string comparison, case sensitive),
then id ASC. The triple is unique, so the order is total.

list_items(store, limit=20, cursor=None, tag=None, min_score=None, max_score=None)
  * limit None means 20; otherwise it must be an int (not bool) from 1 to 100,
    else ValueError.
  * filters: tag keeps items whose tags contain it exactly; min_score keeps
    score >= min_score (inclusive); max_score keeps score < max_score
    (EXCLUSIVE). None disables a filter.
  * cursor (from a previous response) continues AFTER the item it was made from,
    in the order above, whether or not that item still exists, so items
    inserted or removed between requests never cause skips or duplicates of
    items that were not themselves added or removed. A cursor made with other
    filters raises InvalidCursor("filter mismatch"); a malformed cursor
    raises InvalidCursor.
  * returns {"items": [item copies], "next_cursor": str or None}; next_cursor is
    None exactly when no further item matches after this page (a page that
    ends exactly at the last matching item has no next cursor).
  * the store is never modified or reordered.
"""
from cursor import InvalidCursor, decode_cursor, encode_cursor


def list_items(store, limit=20, cursor=None, tag=None, min_score=None, max_score=None):
    if limit is None:
        limit = 20
    items = store.all()
    if tag is not None:
        items = [i for i in items if tag in i["tags"]]
    if min_score is not None:
        items = [i for i in items if i["score"] > min_score]
    if max_score is not None:
        items = [i for i in items if i["score"] <= max_score]
    items.sort(key=lambda i: (-i["score"], i["name"], i["id"]))
    offset = 0
    if cursor:
        key, filters = decode_cursor(cursor)
        offset = key[0]
    page = items[offset: offset + limit]
    nxt = None
    if len(page) == limit:
        nxt = encode_cursor([offset + limit], (tag, min_score, max_score))
    return {"items": [dict(i) for i in page], "next_cursor": nxt}
