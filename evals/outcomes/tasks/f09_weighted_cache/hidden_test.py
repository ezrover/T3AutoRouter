import pytest

from cache import Cache, CacheFull
from clock import FakeClock
from loader import get_or_load
from policy import plan_eviction


def mk(maxw=10, ttl=None):
    clock = FakeClock()
    return Cache(maxw, clock, ttl), clock


def test_plan_eviction():
    ents = [("a", 3, False), ("b", 5, True), ("c", 2, False), ("d", 9, False)]
    assert plan_eviction(ents, 0) == [] and plan_eviction(ents, -4) == []
    assert plan_eviction(ents, 3) == ["a"]
    assert plan_eviction(ents, 4) == ["a", "c"]
    assert plan_eviction(ents, 5) == ["a", "c"]
    assert plan_eviction(ents, 6) == ["a", "c", "d"]
    assert plan_eviction(ents, 15) is None
    assert plan_eviction([], 1) is None
    assert plan_eviction([("p", 9, True)], 1) is None


def test_constructor_validation():
    for bad in (0, -1, 1.5, True, "3"):
        with pytest.raises(ValueError):
            Cache(bad, FakeClock())
    for bad in (0, -2):
        with pytest.raises(ValueError):
            Cache(3, FakeClock(), default_ttl=bad)
    Cache(1, FakeClock(), default_ttl=0.5)


def test_expiry_boundary_exclusive():
    c, clock = mk(ttl=10)
    c.set("a", 1)
    c.set("b", 2, ttl=3)
    clock.advance(2)
    assert c.get("b") == 2
    clock.advance(1)                      # t=3: b expires exactly now
    assert c.get("b") is None and "b" not in c and c.peek("b", "gone") == "gone"
    assert c.stats() == {"hits": 1, "misses": 1, "evictions": 0, "expirations": 1}
    clock.advance(6)                      # t=9
    assert c.get("a") == 1
    clock.advance(1)                      # t=10
    assert c.get("a", "x") == "x"
    assert c.stats()["expirations"] == 2


def test_set_validation_and_atomicity_of_bad_args():
    c, _ = mk(5)
    c.set("a", 1, weight=2)
    for w in (0, -1, 1.0, True, "2"):
        with pytest.raises(ValueError):
            c.set("a", 9, weight=w)
    for t in (0, -1):
        with pytest.raises(ValueError):
            c.set("a", 9, ttl=t)
    with pytest.raises(CacheFull):
        c.set("a", 9, weight=6)
    assert c.get("a") == 1 and c.weight() == 2 and c.stats()["evictions"] == 0


def test_len_weight_keys_ignore_expired():
    c, clock = mk(10)
    c.set("a", 1, weight=3, ttl=5)
    c.set("b", 2, weight=4)
    c.set("c", 3, weight=1, ttl=2)
    clock.advance(5)
    assert len(c) == 1 and c.weight() == 4 and c.keys() == ["b"]
    assert "a" not in c and "b" in c
    assert c.stats()["expirations"] == 0          # nothing was removed by those queries
    assert c.purge() == 2
    assert c.stats()["expirations"] == 2 and c.purge() == 0


def test_expired_weight_is_not_counted_and_gets_dropped_on_set():
    c, clock = mk(6)
    c.set("a", 1, weight=3, ttl=1)
    c.set("b", 2, weight=3)
    clock.advance(1)
    c.set("c", 3, weight=3)                       # fits because a expired: nothing evicted
    assert c.keys() == ["b", "c"]
    assert c.stats() == {"hits": 0, "misses": 0, "evictions": 0, "expirations": 1}


def test_lru_eviction_and_recency():
    c, _ = mk(3)
    for k in "abc":
        c.set(k, k)
    c.get("a")
    assert c.keys() == ["b", "c", "a"]
    assert c.peek("b") == "b" and c.keys() == ["b", "c", "a"]     # peek: no recency change
    assert "b" in c and c.keys() == ["b", "c", "a"]
    c.set("d", "d")
    assert c.keys() == ["c", "a", "d"] and c.stats()["evictions"] == 1
    c.set("a", "A")                                # replace: becomes MRU, no eviction
    assert c.keys() == ["c", "d", "a"] and c.stats()["evictions"] == 1


def test_eviction_takes_lru_order_not_heaviest():
    c, _ = mk(10)
    c.set("big", 1, weight=6)
    c.set("s1", 1, weight=1)
    c.set("s2", 1, weight=1)
    c.set("s3", 1, weight=1)
    c.set("new", 1, weight=3)                      # needs 2 freed: LRU order is big (6) -> frees enough alone
    assert c.keys() == ["s1", "s2", "s3", "new"]
    assert c.stats()["evictions"] == 1


def test_pinned_never_evicted_but_expires():
    c, clock = mk(4)
    c.set("p", 1, weight=2, pinned=True, ttl=5)
    c.set("a", 1, weight=1)
    c.set("b", 1, weight=1)
    c.set("c", 1, weight=2)
    assert c.keys() == ["p", "c"] and c.stats()["evictions"] == 2
    assert "p" in c
    clock.advance(5)
    assert "p" not in c
    c.set("d", 1, weight=4)
    assert c.keys() == ["d"]


def test_replacing_key_resets_pin_and_weight():
    c, _ = mk(4)
    c.set("p", 1, weight=3, pinned=True)
    c.set("p", 2, weight=1)                         # replaced, no longer pinned
    c.set("q", 1, weight=3)
    c.set("r", 1, weight=1)                         # needs 1 freed: p is LRU and unpinned now
    assert c.keys() == ["q", "r"] and c.weight() == 4


def test_full_with_pins_is_atomic():
    c, clock = mk(5)
    c.set("p", "P", weight=3, pinned=True)
    c.set("a", "A", weight=1, ttl=100)
    c.set("e", "E", weight=1, ttl=1)
    clock.advance(1)                                # e is expired but not yet removed
    before = (c.keys(), c.weight(), c.stats(), c.peek("a"))
    with pytest.raises(CacheFull):
        c.set("big", 1, weight=4)                   # live: p3 + a1 = 4; need 3 more than free... only a evictable
    assert (c.keys(), c.weight(), c.stats(), c.peek("a")) == before
    assert c.purge() == 1                           # the expired entry was not purged by the failed set


def test_failed_set_keeps_old_value_of_same_key():
    c, _ = mk(4)
    c.set("k", "old", weight=2)
    c.set("p", 1, weight=2, pinned=True)
    with pytest.raises(CacheFull):
        c.set("k", "new", weight=3)                 # needs 3, only k itself (2) could be replaced, p pinned
    assert c.get("k") == "old"


def test_set_same_key_larger_weight_uses_its_own_old_weight():
    c, _ = mk(4)
    c.set("k", 1, weight=2)
    c.set("x", 1, weight=1)
    c.set("k", 2, weight=3)                         # old k freed (2): 1 + 3 = 4 fits, x stays
    assert c.keys() == ["x", "k"] and c.stats()["evictions"] == 0


def test_pin_unpin_errors_and_effects():
    c, clock = mk(2)
    c.set("a", 1)
    c.set("b", 1)
    c.pin("a")
    c.set("c", 1)
    assert c.keys() == ["a", "c"]
    c.unpin("a")
    c.set("d", 1)
    assert c.keys() == ["c", "d"]
    for fn in (c.pin, c.unpin):
        with pytest.raises(KeyError):
            fn("nope")
    c.set("t", 1, ttl=1)
    clock.advance(1)
    with pytest.raises(KeyError):
        c.pin("t")


def test_pin_does_not_change_recency():
    c, _ = mk(5)
    c.set("a", 1)
    c.set("b", 1)
    c.pin("a")
    c.unpin("a")
    assert c.keys() == ["a", "b"]


def test_delete_and_stats_counters():
    c, clock = mk(5)
    c.set("a", 1, ttl=1)
    c.set("b", 1)
    assert c.delete("b") is True and c.delete("b") is False
    clock.advance(1)
    assert c.delete("a") is False
    assert c.stats() == {"hits": 0, "misses": 0, "evictions": 0, "expirations": 1}
    s = c.stats()
    s["hits"] = 99
    assert c.stats()["hits"] == 0


def test_get_default_and_none_value():
    c, _ = mk()
    c.set("n", None)
    assert c.get("n", "dflt") is None and c.stats()["hits"] == 1
    assert c.get("zz", "dflt") == "dflt" and c.stats()["misses"] == 1


def test_loader_caches_values_and_none():
    c, clock = mk(10, ttl=100)
    calls = []

    def load(k):
        calls.append(k)
        return None if k == "nil" else k.upper()

    assert get_or_load(c, "a", load) == "A" and get_or_load(c, "a", load) == "A"
    assert get_or_load(c, "nil", load) is None and get_or_load(c, "nil", load) is None
    assert calls == ["a", "nil"]
    assert c.stats()["hits"] == 2 and c.stats()["misses"] == 2


def test_loader_negative_caching():
    c, clock = mk(10)
    calls = []

    def load(k):
        calls.append(k)
        raise KeyError(k)

    with pytest.raises(KeyError) as first:
        get_or_load(c, "x", load, neg_ttl=3)
    clock.advance(2)
    with pytest.raises(KeyError):
        get_or_load(c, "x", load, neg_ttl=3)
    assert calls == ["x"] and c.stats()["hits"] == 1
    clock.advance(1)
    with pytest.raises(KeyError):
        get_or_load(c, "x", load, neg_ttl=3)
    assert calls == ["x", "x"]
    assert c.weight() == 1


def test_loader_other_errors_not_cached():
    c, _ = mk()
    state = {"n": 0}

    def load(k):
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("down")
        return "ok"

    with pytest.raises(RuntimeError):
        get_or_load(c, "k", load)
    assert len(c) == 0
    assert get_or_load(c, "k", load) == "ok"


def test_loader_weigher_ttl_and_cachefull():
    c, clock = mk(5)
    assert get_or_load(c, "a", lambda k: "xx", ttl=2, weigher=len) == "xx" and c.weight() == 2
    clock.advance(2)
    assert "a" not in c
    assert get_or_load(c, "huge", lambda k: "x" * 9, weigher=len) == "x" * 9      # too heavy: returned, not cached
    assert "huge" not in c
    c.set("p", 1, weight=4, pinned=True)
    assert get_or_load(c, "q", lambda k: "yy", weigher=len) == "yy" and "q" not in c
    with pytest.raises(ValueError):
        get_or_load(c, "z", lambda k: "", weigher=len)
    assert get_or_load(c, "n", lambda k: 5, neg_ttl=1) == 5
    c.unpin("p")
    with pytest.raises(KeyError):
        get_or_load(c, "gone", lambda k: (_ for _ in ()).throw(KeyError(k)))
