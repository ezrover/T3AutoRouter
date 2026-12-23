import pytest
from cache import LoadingCache
from service import ProfileService


def test_cache_and_stats():
    calls = []
    c = LoadingCache(lambda k: calls.append(k) or k.upper())
    assert c.get("a") == "A" and c.get("a") == "A"
    assert calls == ["a"]
    assert c.stats.snapshot() == {"hits": 1, "loads": 1}


def test_error_not_cached():
    n = []

    def loader(k):
        n.append(1)
        if len(n) == 1:
            raise KeyError(k)
        return 5

    c = LoadingCache(loader)
    with pytest.raises(KeyError):
        c.get("x")
    assert c.peek("x") is None
    assert c.get("x") == 5


def test_service_refresh():
    vals = iter([1, 2])
    svc = ProfileService(LoadingCache(lambda k: next(vals)))
    assert svc.get_profile("u") == 1
    assert svc.refresh("u") == 2
    assert svc.get_profiles(["u"]) == {"u": 2}
