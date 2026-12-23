import base64
import json

import pytest

from api import handle
from cursor import InvalidCursor, decode_cursor, encode_cursor
from query import list_items
from store import Store


def make(rows):
    s = Store()
    for name, score, tags in rows:
        s.add(name, score, tags)
    return s


ROWS = [("b", 5, ["x"]), ("a", 5, ["x", "y"]), ("c", 9, []), ("d", 1, ["y"]), ("B", 5, ["y"]), ("e", 7, ["x"])]


def names(r):
    return [i["name"] for i in r["items"]]


def walk(store, **kw):
    out, cur = [], None
    for _ in range(50):
        r = list_items(store, cursor=cur, **kw)
        out += names(r)
        cur = r["next_cursor"]
        if cur is None:
            return out
    raise AssertionError("did not terminate")


def test_order_score_desc_name_asc_case_sensitive_then_id():
    s = make(ROWS + [("a", 5, [])])
    assert names(list_items(s)) == ["c", "e", "B", "a", "a", "b", "d"]
    ids = [i["id"] for i in list_items(s)["items"] if i["name"] == "a"]
    assert ids == [2, 7]


def test_store_not_modified_or_reordered_and_copies():
    s = make(ROWS)
    before = [i["id"] for i in s.all()]
    r = list_items(s, limit=2)
    r["items"][0]["name"] = "ZZZ"
    r["items"][0]["tags"].append("hack")
    assert [i["id"] for i in s.all()] == before
    assert s.all()[2]["name"] == "c" and s.all()[2]["tags"] == []
    s.all().clear()
    s.all()[0]["tags"].append("z")
    assert len(s.all()) == 6 and s.all()[0]["tags"] == ["x"]


def test_paging_exact_end_has_no_cursor():
    s = make(ROWS)
    r = list_items(s, limit=6)
    assert r["next_cursor"] is None and len(r["items"]) == 6
    r = list_items(s, limit=5)
    assert r["next_cursor"] is not None
    assert names(list_items(s, limit=5, cursor=r["next_cursor"])) == ["d"]
    assert list_items(s, limit=5, cursor=r["next_cursor"])["next_cursor"] is None
    assert list_items(make([]), limit=3) == {"items": [], "next_cursor": None}
    assert walk(s, limit=2) == ["c", "e", "B", "a", "b", "d"]
    assert walk(s, limit=3) == ["c", "e", "B", "a", "b", "d"]


def test_no_skip_or_duplicate_when_items_change_between_pages():
    s = make(ROWS)
    r = list_items(s, limit=2)
    assert names(r) == ["c", "e"]
    last_id = r["items"][-1]["id"]
    s.add("z", 8, [])                      # sorts before the cursor position: must not reappear
    s.add("f", 7, [])                      # sorts after e, so it IS on the next pages
    s.add("a2", 1, [])
    r2 = list_items(s, limit=3, cursor=r["next_cursor"])
    assert names(r2) == ["f", "B", "a"]
    s.remove(last_id)                      # remove the item the cursor was made from
    r3 = list_items(s, limit=2, cursor=r["next_cursor"])
    assert names(r3) == ["f", "B"]


def test_cursor_survives_deleting_its_item():
    s = make(ROWS)
    r = list_items(s, limit=1)
    assert names(r) == ["c"]
    s.remove(3)
    assert walk_from(s, r["next_cursor"]) == ["e", "B", "a", "b", "d"]


def walk_from(s, cur):
    out = []
    while cur:
        r = list_items(s, limit=2, cursor=cur)
        out += names(r)
        cur = r["next_cursor"]
    return out


def test_ids_never_reused():
    s = Store()
    a = s.add("a", 1)
    s.remove(a)
    assert s.add("b", 1) == 2
    assert s.remove(99) is False


def test_filters_inclusive_exclusive_and_tag():
    s = make(ROWS)
    assert names(list_items(s, min_score=7)) == ["c", "e"]
    assert names(list_items(s, max_score=7)) == ["B", "a", "b", "d"]
    assert names(list_items(s, min_score=5, max_score=9)) == ["e", "B", "a", "b"]
    assert names(list_items(s, tag="y")) == ["B", "a", "d"]
    assert names(list_items(s, tag="x", min_score=6)) == ["e"]
    assert names(list_items(s, tag="xx")) == []
    assert names(list_items(s, tag="")) == []                # '' is a tag value, not "no filter"
    assert walk(s, limit=1, tag="y") == ["B", "a", "d"]
    assert walk(s, limit=1, min_score=5, max_score=9) == ["e", "B", "a", "b"]


def test_cursor_filter_mismatch():
    s = make(ROWS)
    r = list_items(s, limit=1, tag="x")
    with pytest.raises(InvalidCursor, match="filter mismatch"):
        list_items(s, limit=1, cursor=r["next_cursor"], tag="y")
    with pytest.raises(InvalidCursor, match="filter mismatch"):
        list_items(s, limit=1, cursor=r["next_cursor"])
    r = list_items(s, limit=1, min_score=1, max_score=10)
    with pytest.raises(InvalidCursor):
        list_items(s, cursor=r["next_cursor"], min_score=1, max_score=9)
    assert names(list_items(s, limit=1, cursor=r["next_cursor"], min_score=1, max_score=10)) == ["e"]


@pytest.mark.parametrize("limit", [0, -1, 101, 1.0, "5", True, False])
def test_bad_limit(limit):
    with pytest.raises(ValueError):
        list_items(make(ROWS), limit=limit)


def test_limit_bounds_ok():
    s = make(ROWS)
    assert len(list_items(s, limit=100)["items"]) == 6
    assert len(list_items(s, limit=1)["items"]) == 1
    assert len(list_items(s, limit=None)["items"]) == 6


def b64(obj):
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")


def test_cursor_format_roundtrip():
    c = encode_cursor((5, "ünï/x?", 12), ("t", None, 7))
    assert "=" not in c and all(ch.isalnum() or ch in "-_" for ch in c)
    assert decode_cursor(c) == ((5, "ünï/x?", 12), ("t", None, 7))
    for n in range(0, 12):
        c = encode_cursor((1, "n" * n, 2), (None, None, None))
        assert "=" not in c and decode_cursor(c)[0] == (1, "n" * n, 2)
    assert json.loads(base64.urlsafe_b64decode(encode_cursor((1, "a", 2), (None, 3, None)) + "==")) == \
        {"k": [1, "a", 2], "f": [None, 3, None]}


@pytest.mark.parametrize("bad", [
    5, b"abc", "", "!!!", "abc$", "e30", b64({}), b64({"k": [1, "a", 2]}), b64({"k": [1, "a"], "f": [None, None, None]}),
    b64({"k": [True, "a", 2], "f": [None, None, None]}), b64({"k": [1, 5, 2], "f": [None, None, None]}),
    b64({"k": [1, "a", 2.5], "f": [None, None, None]}), b64({"k": [1, "a", 2], "f": [5, None, None]}),
    b64({"k": [1, "a", 2], "f": [None, "7", None]}), b64({"k": [1, "a", 2], "f": [None, None, True]}),
    b64([1, 2]), b64("str"), base64.urlsafe_b64encode(b"\xff\xfe").decode(),
    base64.b64encode(b'{"k":[1,"a",2],"f":[null,null,null]}').decode().replace("e", "+") + "?",
])
def test_invalid_cursors(bad):
    with pytest.raises(InvalidCursor):
        decode_cursor(bad)
    with pytest.raises(ValueError):
        list_items(make(ROWS), cursor=bad)


def test_decode_none():
    with pytest.raises(InvalidCursor):
        decode_cursor(None)


def test_api_parsing():
    s = make(ROWS)
    r = handle(s, {"limit": "2", "tag": "x"})
    assert r["status"] == 200 and [i["name"] for i in r["items"]] == ["e", "a"]
    r2 = handle(s, {"limit": "2", "tag": "x", "cursor": r["next_cursor"]})
    assert r2["status"] == 200 and [i["name"] for i in r2["items"]] == ["b"] and r2["next_cursor"] is None
    assert handle(s, {"limit": "", "cursor": "", "tag": "", "min_score": ""})["status"] == 200
    assert len(handle(s, {})["items"]) == 6
    for name in ("limit", "min_score", "max_score"):
        for bad in ("1.5", " ", "abc", "1e2"):
            assert handle(s, {name: bad}) == {"status": 400, "error": f"bad {name}"}
    assert handle(s, {"limit": "0"})["status"] == 400
    assert handle(s, {"limit": "101"})["status"] == 400
    r = handle(s, {"cursor": "garbage!"})
    assert r["status"] == 400 and isinstance(r["error"], str) and r["error"]
    r = handle(s, {"limit": "1", "tag": "x"})
    assert handle(s, {"limit": "1", "tag": "y", "cursor": r["next_cursor"]}) == {"status": 400, "error": "filter mismatch"}
    assert handle(s, {"min_score": "-3"})["status"] == 200
