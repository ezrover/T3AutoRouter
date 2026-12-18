from clock import FakeClock
from cache import TTLCache

def mk(cap=3, ttl=10):
    c = FakeClock()
    return c, TTLCache(cap, ttl, c)

def test_expiry_boundary():
    c, k = mk()
    k.set("a", 1)
    c.advance(9)
    assert k.get("a") == 1
    c.advance(1)
    assert k.get("a") is None
    assert k.get("a", "d") == "d"
    assert "a" not in k

def test_len_and_contains_ignore_expired():
    c, k = mk()
    k.set("a", 1)
    k.set("b", 2, ttl=3)
    c.advance(3)
    assert len(k) == 1
    assert "b" not in k and "a" in k
    assert k.keys() == ["a"]

def test_get_refreshes_recency():
    c, k = mk(cap=2)
    k.set("a", 1)
    k.set("b", 2)
    k.get("a")
    k.set("c", 3)
    assert k.keys() == ["a", "c"]
    assert k.get("b") is None

def test_set_existing_refreshes_recency_and_ttl():
    c, k = mk(cap=2)
    k.set("a", 1)
    k.set("b", 2)
    c.advance(6)
    k.set("a", 10)
    k.set("c", 3)
    assert k.keys() == ["a", "c"]
    c.advance(6)       # b would be long gone, a was reset at t=6 -> expires 16
    assert k.get("a") == 10

def test_eviction_prefers_expired():
    c, k = mk(cap=2)
    k.set("a", 1, ttl=100)
    k.set("b", 2, ttl=5)
    c.advance(6)
    k.set("c", 3)
    assert k.keys() == ["a", "c"]

def test_eviction_lru_when_all_live():
    c, k = mk(cap=3)
    for i, key in enumerate("abcd"):
        k.set(key, i)
    assert k.keys() == ["b", "c", "d"]

def test_contains_not_a_use():
    c, k = mk(cap=2)
    k.set("a", 1)
    k.set("b", 2)
    assert "a" in k
    k.set("c", 3)
    assert k.keys() == ["b", "c"]

def test_per_entry_ttl_override_and_replace():
    c, k = mk()
    k.set("a", 1, ttl=2)
    k.set("a", 2)            # default ttl now
    c.advance(5)
    assert k.get("a") == 2

def test_delete():
    c, k = mk()
    k.set("a", 1)
    k.set("b", 2, ttl=1)
    c.advance(1)
    assert k.delete("a") is True
    assert k.delete("a") is False
    assert k.delete("b") is False
    assert len(k) == 0

def test_expired_get_does_not_resurrect_order():
    c, k = mk(cap=2)
    k.set("a", 1, ttl=1)
    k.set("b", 2)
    c.advance(1)
    assert k.get("a") is None
    k.set("c", 3)
    k.set("d", 4)
    assert k.keys() == ["c", "d"]
