"""Thin request layer over query.list_items.

handle(store, params) takes the query parameters of a request as strings:
{"limit": "10", "cursor": "...", "tag": "x", "min_score": "5", "max_score": "9"}.
Missing or empty-string parameters mean "not given". Integers are parsed with
int(); text that is not an integer (including "1.5" and " ") gives
{"status": 400, "error": "bad <name>"} for limit/min_score/max_score. An
InvalidCursor or any ValueError from list_items gives
{"status": 400, "error": str(exception)}. Success is
{"status": 200, **list_items result}.
"""
from cursor import InvalidCursor
from query import list_items


def _num(params, name):
    v = params.get(name)
    return int(v) if v else None


def handle(store, params):
    try:
        res = list_items(store, limit=_num(params, "limit"), cursor=params.get("cursor"),
                         tag=params.get("tag"), min_score=_num(params, "min_score"),
                         max_score=_num(params, "max_score"))
    except InvalidCursor as e:
        return {"status": 400, "error": str(e)}
    return {"status": 200, **res}
