import pytest
from feed import list_page
from models import Item
from store import ItemStore


def walk(store, limit, **kw):
    out, cur, pages = [], None, []
    for _ in range(500):
        p = list_page(store, limit, cursor=cur, **kw)
        pages.append(p)
        out += [i.id for i in p.items]
        cur = p.next_cursor
        if cur is None:
            return out, pages
    raise AssertionError("did not terminate")


def build(n=40, tie=False):
    s = ItemStore()
    for i in range(1, n + 1):
        sc = 7 if tie else (i * 37) % 11 - 4
        s.add(Item(i, sc, ("x",) if i % 3 == 0 else ("y",)))
    return s


@pytest.mark.parametrize("limit", [1, 2, 3, 5, 7, 40, 100])
def test_walk_all_with_ties_and_negatives(limit):
    s = build(40)
    out, _ = walk(s, limit)
    assert out == [i.id for i in s.all_sorted()]


@pytest.mark.parametrize("limit", [1, 2, 4])
def test_all_equal_scores(limit):
    s = build(25, tie=True)
    out, _ = walk(s, limit)
    assert out == list(range(1, 26))


@pytest.mark.parametrize("limit", [1, 3, 4])
def test_tag_filter_full_pages(limit):
    s = build(40)
    want = [i.id for i in s.all_sorted() if "x" in i.tags]
    out, pages = walk(s, limit, tag="x")
    assert out == want
    for p in pages[:-1]:
        assert len(p.items) == limit
    assert 1 <= len(pages[-1].items) <= limit


def test_min_score_and_tag():
    s = build(40)
    want = [i.id for i in s.all_sorted() if "y" in i.tags and i.score >= 2]
    out, _ = walk(s, 3, tag="y", min_score=2)
    assert out == want


def test_exact_exhaustion_has_no_cursor():
    s = build(6)
    p = list_page(s, 6)
    assert len(p.items) == 6 and p.next_cursor is None


def test_empty_result():
    p = list_page(build(6), 3, tag="nope")
    assert p.items == [] and p.next_cursor is None


def test_cursor_survives_removal_of_its_item():
    s = build(10)
    p = list_page(s, 3)
    last = p.items[-1].id
    s.remove(last)
    rest = list_page(s, 100, cursor=p.next_cursor)
    all_ids = [i.id for i in s.all_sorted()]
    assert [i.id for i in rest.items] == all_ids[len(p.items) - 1:]


def test_cursor_survives_rescore_of_its_item():
    s = ItemStore()
    for i, sc in enumerate([9, 8, 7, 6], start=1):
        s.add(Item(i, sc))
    p = list_page(s, 2)
    s.update_score(2, 100)
    rest = list_page(s, 10, cursor=p.next_cursor)
    assert [i.id for i in rest.items] == [3, 4]


def test_new_item_after_cursor_is_shown():
    s = ItemStore()
    for i, sc in enumerate([9, 8, 7], start=1):
        s.add(Item(i, sc))
    p = list_page(s, 1)
    s.add(Item(10, 8))
    rest = list_page(s, 10, cursor=p.next_cursor)
    assert [i.id for i in rest.items] == [2, 10, 3]


def test_cursors_are_url_safe_text():
    s = build(40)
    _, pages = walk(s, 1)
    for p in pages[:-1]:
        assert isinstance(p.next_cursor, str)
        assert all(c.isalnum() or c in "-_" for c in p.next_cursor)


def test_bad_limit():
    with pytest.raises(ValueError):
        list_page(build(3), -1)
