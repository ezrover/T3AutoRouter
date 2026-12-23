import random
import pytest
from store import ItemStore
import api


def build(n=30, seed=1):
    rnd = random.Random(seed)
    s = ItemStore()
    for i in range(n):
        s.add(rnd.choice(["Apple", "apple pie", "Banana", "cherry", "Date"]) + str(i % 4),
              rnd.choice(["a", "b", "c"]), rnd.choice([100, 200, 300, 400]),
              rnd.sample(["x", "y", "z"], rnd.randint(0, 3)))
    return s


def walk(store, **params):
    out, cur, pages = [], None, 0
    while True:
        p = dict(params)
        if cur:
            p["cursor"] = cur
        r = api.list_items(store, p)
        out += r["items"]
        pages += 1
        cur = r["next_cursor"]
        if cur is None:
            return out, pages


def test_default_all_and_no_cursor():
    s = build(5)
    r = api.list_items(s, {})
    assert [i["id"] for i in r["items"]] == [1, 2, 3, 4, 5]
    assert r["next_cursor"] is None


def test_default_limit_20():
    r = api.list_items(build(30), {})
    assert len(r["items"]) == 20 and r["next_cursor"] is not None


def test_exact_multiple_has_no_trailing_cursor():
    s = build(6)
    r = api.list_items(s, {"limit": "6"})
    assert r["next_cursor"] is None
    r = api.list_items(s, {"limit": "3"})
    r2 = api.list_items(s, {"limit": "3", "cursor": r["next_cursor"]})
    assert r2["next_cursor"] is None and len(r2["items"]) == 3


@pytest.mark.parametrize("sort", ["id", "-id", "name", "-name", "price", "-price"])
def test_walk_matches_oracle(sort):
    s = build(37)
    got, pages = walk(s, sort=sort, limit="5")
    assert pages == 8
    desc = sort.startswith("-")
    f = sort.lstrip("-")
    key = {"id": lambda i: (i.id, i.id), "name": lambda i: (i.name, i.id),
           "price": lambda i: (i.price_cents, i.id)}[f]
    exp = sorted(s.all(), key=key, reverse=desc)
    assert [i["id"] for i in got] == [i.id for i in exp]


def test_filters():
    s = build(60, seed=3)
    got, _ = walk(s, category="b", min_price="200", max_price="300", q="APPLE",
                  tag=["x", "y"], limit="2", sort="-price")
    exp = [i for i in s.all() if i.category == "b" and 200 <= i.price_cents <= 300
           and "apple" in i.name.lower() and {"x", "y"} <= i.tags]
    exp.sort(key=lambda i: (i.price_cents, i.id), reverse=True)
    assert exp and [g["id"] for g in got] == [i.id for i in exp]


def test_single_tag_string():
    s = build(40, seed=5)
    got, _ = walk(s, tag="z")
    assert [g["id"] for g in got] == [i.id for i in s.all() if "z" in i.tags]


def test_stable_under_delete_and_insert():
    s = build(20, seed=2)
    r1 = api.list_items(s, {"limit": "5", "sort": "price"})
    last = r1["items"][-1]
    s.delete(last["id"])           # delete the cursor item itself
    s.delete(r1["items"][0]["id"])  # and an already-seen one
    new = s.add("zzz", "a", 1)      # sorts before everything seen: must not appear
    r2 = api.list_items(s, {"limit": "5", "sort": "price", "cursor": r1["next_cursor"]})
    seen = {i["id"] for i in r1["items"]}
    assert not (seen & {i["id"] for i in r2["items"]})
    assert new.id not in {i["id"] for i in r2["items"]}
    rest = sorted((i for i in s.all() if (i.price_cents, i.id) > (last["price_cents"], last["id"])),
                  key=lambda i: (i.price_cents, i.id))
    assert [i["id"] for i in r2["items"]] == [i.id for i in rest[:5]]


def test_inserted_after_cursor_appears():
    s = build(12, seed=4)
    r1 = api.list_items(s, {"limit": "5"})
    new = s.add("n", "a", 5)
    got = api.list_items(s, {"limit": "100", "cursor": r1["next_cursor"]})
    assert new.id in [i["id"] for i in got["items"]]


@pytest.mark.parametrize("params", [
    {"limit": "0"}, {"limit": "101"}, {"limit": "abc"}, {"limit": "2.5"},
    {"sort": "color"}, {"sort": "--id"}, {"cursor": "!!!"}, {"cursor": ""},
    {"min_price": "x"}, {"max_price": "1e3"},
])
def test_bad_input(params):
    with pytest.raises(ValueError):
        api.list_items(build(5), params)


def test_cursor_wrong_sort():
    s = build(10)
    c = api.list_items(s, {"limit": "2", "sort": "name"})["next_cursor"]
    with pytest.raises(ValueError):
        api.list_items(s, {"sort": "price", "cursor": c})
    with pytest.raises(ValueError):
        api.list_items(s, {"sort": "-name", "cursor": c})
    with pytest.raises(ValueError):
        api.list_items(s, {"cursor": c})


def test_limit_bounds_ok():
    s = build(120, seed=9)
    assert len(api.list_items(s, {"limit": "100"})["items"]) == 100
    assert len(api.list_items(s, {"limit": "1"})["items"]) == 1
