from api import handle
from query import list_items
from store import Store


def make():
    s = Store()
    for n, sc in [("b", 5), ("a", 5), ("c", 9), ("d", 1)]:
        s.add(n, sc, ["t"])
    return s


def test_order_and_first_page():
    r = list_items(make(), limit=2)
    assert [i["name"] for i in r["items"]] == ["c", "a"]
    assert r["next_cursor"]


def test_api():
    r = handle(make(), {"limit": "3"})
    assert r["status"] == 200 and len(r["items"]) == 3
