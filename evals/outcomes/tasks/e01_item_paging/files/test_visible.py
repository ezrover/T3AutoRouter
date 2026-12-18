from store import ItemStore
import api


def make():
    s = ItemStore()
    s.add("Widget", "tools", 500, ["a"])
    s.add("gadget", "tools", 1500, ["a", "b"])
    s.add("Doohickey", "toys", 250)
    return s


def test_list_all_by_id():
    r = api.list_items(make(), {})
    assert [i["id"] for i in r["items"]] == [1, 2, 3]
    assert r["items"][1]["tags"] == ["a", "b"]


def test_get_item():
    assert api.get_item(make(), 3)["name"] == "Doohickey"


def test_get_missing():
    try:
        api.get_item(make(), 99)
    except KeyError:
        pass
    else:
        raise AssertionError
