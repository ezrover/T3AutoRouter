from feed import list_page
from models import Item
from store import ItemStore


def make():
    s = ItemStore()
    for i, sc in enumerate([50, 40, 30, 20, 10], start=1):
        s.add(Item(i, sc, ("a",) if i % 2 else ("b",)))
    return s


def test_first_page():
    p = list_page(make(), 2)
    assert [i.id for i in p.items] == [1, 2]
    assert p.next_cursor is not None


def test_second_page():
    s = make()
    p = list_page(s, 2)
    p2 = list_page(s, 2, cursor=p.next_cursor)
    assert [i.id for i in p2.items] == [3, 4]


def test_bad_limit():
    import pytest
    with pytest.raises(ValueError):
        list_page(make(), 0)
