"""Keyset-paginated feed.

Feed order is score descending, ties by id ascending (see ItemStore.all_sorted).
A cursor marks a *position* in that order, not an offset: the next page holds
the matching items that come strictly after the item that ended the previous
page, even if that item has since been removed or re-scored.

list_page returns a Page with exactly `limit` items unless fewer matching items
remain. next_cursor is None when no matching item remains after this page.
limit < 1 raises ValueError.
"""
from dataclasses import dataclass

from cursor import decode, encode
from filters import matches


@dataclass
class Page:
    items: list
    next_cursor: object = None


def list_page(store, limit, cursor=None, tag=None, min_score=None) -> Page:
    if limit < 1:
        raise ValueError("limit must be >= 1")
    items = store.all_sorted()
    if cursor is not None:
        cs, cid = decode(cursor)
        items = [i for i in items if (i.score, i.id) < (cs, cid)]
    page = items[:limit]
    page = [i for i in page if matches(i, tag, min_score)]
    next_cursor = encode(page[-1]) if len(page) == limit else None
    return Page(page, next_cursor)
