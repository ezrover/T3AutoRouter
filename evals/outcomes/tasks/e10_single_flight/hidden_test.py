import threading
import pytest
from cache import LoadingCache
from flight import SingleFlight
from service import ProfileService

T = 5


def spin_until(pred, what=""):
    ev = threading.Event()
    for _ in range(3000):
        if pred():
            return
        ev.wait(0.001)
    pytest.fail("never reached: " + what)


def run_threads(n, target):
    out = [None] * n

    def w(i):
        try:
            out[i] = ("ok", target(i))
        except BaseException as e:
            out[i] = ("err", e)

    ts = [threading.Thread(target=w, args=(i,), daemon=True) for i in range(n)]
    for t in ts:
        t.start()
    return ts, out


def join(ts):
    for t in ts:
        t.join(T)
        assert not t.is_alive()


def test_many_callers_share_one_call():
    f = SingleFlight()
    gate = threading.Event()
    calls = []

    def fn():
        calls.append(1)
        gate.wait(T)
        return object()

    ts, out = run_threads(8, lambda i: f.do("k", fn))
    spin_until(lambda: f.waiters("k") == 8, "8 waiters")
    gate.set()
    join(ts)
    assert len(calls) == 1
    vals = [o[1] for o in out]
    assert all(o[0] == "ok" for o in out) and all(v is vals[0] for v in vals)
    assert f.waiters("k") == 0
    assert f.do("k", lambda: "again") == "again"


def test_exception_shared_and_key_freed():
    f = SingleFlight()
    gate = threading.Event()
    err = ValueError("boom")

    def fn():
        gate.wait(T)
        raise err

    ts, out = run_threads(5, lambda i: f.do("k", fn))
    spin_until(lambda: f.waiters("k") == 5)
    gate.set()
    join(ts)
    assert all(o[0] == "err" and o[1] is err for o in out)
    assert f.waiters("k") == 0
    assert f.do("k", lambda: 7) == 7


def test_keys_are_independent():
    f = SingleFlight()
    gate = threading.Event()
    ts, out = run_threads(1, lambda i: f.do("a", lambda: (gate.wait(T), "A")[1]))
    spin_until(lambda: f.waiters("a") == 1)
    assert f.do("b", lambda: "B") == "B"
    assert f.waiters("a") == 1 and f.waiters("b") == 0
    gate.set()
    join(ts)
    assert out[0] == ("ok", "A")


def test_forget_starts_fresh_call_and_old_one_does_not_disturb_it():
    f = SingleFlight()
    g1, g2 = threading.Event(), threading.Event()
    t1, o1 = run_threads(1, lambda i: f.do("k", lambda: (g1.wait(T), "old")[1]))
    spin_until(lambda: f.waiters("k") == 1)
    f.forget("k")
    assert f.waiters("k") == 0
    t2, o2 = run_threads(1, lambda i: f.do("k", lambda: (g2.wait(T), "new")[1]))
    spin_until(lambda: f.waiters("k") == 1)
    g1.set()
    join(t1)
    assert o1[0] == ("ok", "old")
    assert f.waiters("k") == 1            # old call finishing left the new one alone
    t3, o3 = run_threads(1, lambda i: f.do("k", lambda: "never"))
    spin_until(lambda: f.waiters("k") == 2)
    g2.set()
    join(t2 + t3)
    assert o2[0] == ("ok", "new") and o3[0] == ("ok", "new")
    assert f.waiters("k") == 0


class GatedLoader:
    """Call n (0-based) blocks until gates[n] is set; records calls."""

    def __init__(self, n=4):
        self.gates = [threading.Event() for _ in range(n)]
        self.calls = []
        self.lock = threading.Lock()

    def __call__(self, key):
        with self.lock:
            n = len(self.calls)
            self.calls.append(key)
        self.gates[n].wait(T)
        return "%s-v%d" % (key, n)


def test_cache_stampede_single_load():
    ld = GatedLoader()
    c = LoadingCache(ld)
    ts, out = run_threads(10, lambda i: c.get("u"))
    spin_until(lambda: c.flight.waiters("u") == 10)
    ld.gates[0].set()
    join(ts)
    assert [o for o in out] == [("ok", "u-v0")] * 10
    assert ld.calls == ["u"]
    assert c.get("u") == "u-v0"
    assert c.stats.snapshot() == {"hits": 1, "loads": 1}


def test_cache_error_shared_not_cached():
    gate = threading.Event()
    n = []

    def loader(k):
        n.append(1)
        gate.wait(T)
        if len(n) == 1:
            raise RuntimeError("down")
        return "fine"

    c = LoadingCache(loader)
    ts, out = run_threads(4, lambda i: c.get("k"))
    spin_until(lambda: c.flight.waiters("k") == 4)
    gate.set()
    join(ts)
    assert all(o[0] == "err" and isinstance(o[1], RuntimeError) for o in out)
    assert len({id(o[1]) for o in out}) == 1
    assert c.peek("k") is None
    assert c.get("k") == "fine"
    assert len(n) == 2


def test_invalidate_during_load_is_not_cached():
    ld = GatedLoader()
    c = LoadingCache(ld)
    ts, out = run_threads(2, lambda i: c.get("k"))
    spin_until(lambda: c.flight.waiters("k") == 2)
    c.invalidate("k")
    ld.gates[0].set()
    join(ts)
    assert out == [("ok", "k-v0")] * 2       # in-flight callers still get their value
    assert c.peek("k") is None               # ...but it was not stored
    ld.gates[1].set()
    assert c.get("k") == "k-v1"
    assert c.peek("k") == "k-v1"


def test_get_after_invalidate_does_not_join_old_load_and_old_cannot_overwrite():
    ld = GatedLoader()
    c = LoadingCache(ld)
    t_old, o_old = run_threads(1, lambda i: c.get("k"))
    spin_until(lambda: len(ld.calls) == 1 and c.flight.waiters("k") == 1)
    c.invalidate("k")
    t_new, o_new = run_threads(1, lambda i: c.get("k"))
    spin_until(lambda: len(ld.calls) == 2)
    ld.gates[1].set()          # new load finishes first
    join(t_new)
    assert o_new[0] == ("ok", "k-v1") and c.peek("k") == "k-v1"
    ld.gates[0].set()          # stale one finishes last
    join(t_old)
    assert o_old[0] == ("ok", "k-v0")
    assert c.peek("k") == "k-v1"
    assert c.get("k") == "k-v1"
    assert len(ld.calls) == 2


def test_service_refresh_with_concurrent_readers():
    ld = GatedLoader()
    ld.gates[0].set()
    svc = ProfileService(LoadingCache(ld))
    assert svc.get_profile("u") == "u-v0"
    ld.gates[1].set()
    assert svc.refresh("u") == "u-v1"
    assert svc.get_profiles(["u"]) == {"u": "u-v1"}
    assert svc.cache.stats.snapshot()["loads"] == 2
