from cache import Cache
from clock import FakeClock
from loader import get_or_load


def test_basic():
    clock = FakeClock()
    c = Cache(3, clock)
    c.set("a", 1)
    c.set("b", 2)
    assert c.get("a") == 1 and c.get("zz", "d") == "d"
    assert c.stats()["hits"] == 1


def test_eviction_lru():
    c = Cache(2, FakeClock())
    c.set("a", 1)
    c.set("b", 2)
    c.get("a")
    c.set("c", 3)
    assert "b" not in c and "a" in c


def test_loader():
    calls = []
    c = Cache(5, FakeClock())
    assert get_or_load(c, "k", lambda k: calls.append(k) or 7) == 7
    assert get_or_load(c, "k", lambda k: calls.append(k) or 8) == 7
    assert calls == ["k"]
