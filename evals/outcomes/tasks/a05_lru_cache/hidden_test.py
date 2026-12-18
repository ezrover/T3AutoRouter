import pytest
from lru import LRUCache

def test_eviction_order():
    c = LRUCache(2)
    c.put("a", 1); c.put("b", 2); c.put("c", 3)
    assert c.get("a") is None
    assert c.keys() == ["b", "c"]

def test_get_refreshes():
    c = LRUCache(2)
    c.put("a", 1); c.put("b", 2)
    assert c.get("a") == 1
    c.put("c", 3)
    assert "b" not in c and "a" in c and "c" in c
    assert c.keys() == ["a", "c"]

def test_put_update_refreshes_and_no_growth():
    c = LRUCache(2)
    c.put("a", 1); c.put("b", 2); c.put("a", 10)
    assert len(c) == 2
    c.put("c", 3)
    assert c.get("a") == 10 and c.get("b") is None

def test_contains_does_not_refresh():
    c = LRUCache(2)
    c.put("a", 1); c.put("b", 2)
    assert "a" in c
    c.put("c", 3)
    assert "a" not in c

def test_default_and_falsy_values():
    c = LRUCache(2)
    assert c.get("x", 5) == 5
    c.put("z", 0)
    assert c.get("z", 9) == 0
    c.put("n", None)
    assert "n" in c and c.get("n", 9) is None

def test_capacity_zero():
    c = LRUCache(0)
    c.put("a", 1)
    assert len(c) == 0 and c.get("a") is None and c.keys() == []

def test_negative_capacity():
    with pytest.raises(ValueError):
        LRUCache(-1)

def test_delete():
    c = LRUCache(3)
    c.put("a", 1)
    assert c.delete("a") is True
    assert c.delete("a") is False
    assert len(c) == 0

def test_capacity_one():
    c = LRUCache(1)
    c.put(1, "x"); c.put(2, "y")
    assert c.keys() == [2]
