import random
import threading
import pytest
from locks import RWLock
from registry import SettingsRegistry
from service import ConfigService

T = 5


def spin_until(pred, what="condition"):
    ev = threading.Event()
    for _ in range(3000):
        if pred():
            return
        ev.wait(0.001)
    pytest.fail("never reached: " + what)


def start(fn):
    t = threading.Thread(target=fn, daemon=True)
    t.start()
    return t


def test_writer_waits_for_reader_then_runs():
    lock = RWLock()
    lock.acquire_read()
    got = threading.Event()

    def w():
        lock.acquire_write()
        got.set()
        lock.release_write()

    t = start(w)
    spin_until(lambda: lock.waiting_writers == 1, "writer waiting")
    assert lock.active_readers == 1 and not got.is_set()
    lock.release_read()
    assert got.wait(T)
    t.join(T)
    assert lock.waiting_writers == 0 and not lock.writer_active and lock.active_readers == 0


def test_waiting_writer_blocks_new_readers():
    lock = RWLock()
    lock.acquire_read()
    in_w, out_w = threading.Event(), threading.Event()

    def w():
        lock.acquire_write()
        in_w.set()
        out_w.wait(T)
        lock.release_write()

    t = start(w)
    spin_until(lambda: lock.waiting_writers == 1)
    res = []
    r = start(lambda: res.append(lock.acquire_read(timeout=0.2)))  # another thread: new reader
    r.join(T)
    assert res == [False]
    assert lock.active_readers == 1
    lock.release_read()
    assert in_w.wait(T)
    assert lock.writer_active
    late = []
    r2 = start(lambda: late.append(lock.acquire_read(timeout=T)))
    out_w.set()
    r2.join(T)
    t.join(T)
    assert late == [True]


def test_reentrant_read_despite_waiting_writer():
    lock = RWLock()
    lock.acquire_read()
    entered = threading.Event()

    def w():
        lock.acquire_write()
        entered.set()
        lock.release_write()

    t = start(w)
    spin_until(lambda: lock.waiting_writers == 1)
    assert lock.acquire_read(timeout=T) is True
    assert lock.active_readers == 1
    lock.release_read()
    assert not entered.is_set() and lock.active_readers == 1
    lock.release_read()
    assert entered.wait(T)
    t.join(T)


def test_writer_timeout_unblocks_readers_and_resets_count():
    lock = RWLock()
    lock.acquire_read()
    res = []
    t = start(lambda: res.append(lock.acquire_write(timeout=0.05)))
    t.join(T)
    assert res == [False]
    assert lock.waiting_writers == 0 and not lock.writer_active
    out = []
    r = start(lambda: out.append(lock.acquire_read(timeout=T)))
    r.join(T)
    assert out == [True] and lock.active_readers == 2
    lock.release_read()


def test_timeout_zero_is_try():
    lock = RWLock()
    assert lock.acquire_write(timeout=0) is True
    assert lock.acquire_read(timeout=0) is True   # writer thread itself
    lock.release_read()
    res = []
    start(lambda: res.append((lock.acquire_read(timeout=0), lock.acquire_write(timeout=0)))).join(T)
    assert res == [(False, False)]
    lock.release_write()
    assert lock.acquire_read(timeout=0)


def test_waiting_reader_released_when_blocking_writer_times_out():
    lock = RWLock()
    lock.acquire_read()
    out = []
    w = start(lambda: out.append(("w", lock.acquire_write(timeout=0.3))))
    spin_until(lambda: lock.waiting_writers == 1)
    r = start(lambda: out.append(("r", lock.acquire_read(timeout=T))))  # blocks behind writer
    w.join(T); r.join(T)
    assert ("w", False) in out and ("r", True) in out


def test_misuse_raises():
    lock = RWLock()
    with pytest.raises(RuntimeError):
        lock.release_read()
    with pytest.raises(RuntimeError):
        lock.release_write()
    lock.acquire_read()
    with pytest.raises(RuntimeError):
        lock.acquire_write()
    lock.release_read()
    lock.acquire_write()
    with pytest.raises(RuntimeError):
        lock.acquire_write()
    errs = []

    def other():
        try:
            lock.release_write()
        except RuntimeError:
            errs.append(1)

    start(other).join(T)
    assert errs == [1] and lock.writer_active
    lock.release_write()
    with pytest.raises(RuntimeError):
        lock.release_write()


def test_snapshot_does_not_deadlock_when_writer_waits():
    reg = SettingsRegistry()
    reg.set("a", 1)
    started, result = threading.Event(), []
    release = threading.Event()

    def reader():
        reg.lock.acquire_read()
        started.set()
        release.wait(T)
        result.append(reg.snapshot())  # nested read while a writer is queued
        reg.lock.release_read()

    r = start(reader)
    assert started.wait(T)
    w = start(lambda: reg.set("a", 2))
    spin_until(lambda: reg.lock.waiting_writers == 1)
    release.set()
    r.join(T); w.join(T)
    assert not r.is_alive() and not w.is_alive()
    assert result == [{"a": 1}] and reg.get("a") == 2


def test_apply_is_atomic_for_readers():
    reg = SettingsRegistry()
    svc = ConfigService(reg)
    svc.apply({"a": 0, "b": 0})
    stop = threading.Event()
    bad = []

    def reader():
        while not stop.is_set():
            s = svc.settings()
            if s["a"] != s["b"]:
                bad.append(s)

    rs = [start(reader) for _ in range(3)]
    for i in range(1, 300):
        svc.apply({"a": i, "b": i})
    stop.set()
    for r in rs:
        r.join(T)
    assert not bad
    assert svc.settings() == {"a": 299, "b": 299}
    assert len(svc.audit.entries()) == 300


def test_stress_exclusion_invariants():
    lock = RWLock()
    state = {"r": 0, "w": 0}
    guard = threading.Lock()
    bad = []
    barrier = threading.Barrier(8, timeout=T)

    def work(seed):
        rnd = random.Random(seed)
        barrier.wait()
        for _ in range(300):
            if rnd.random() < 0.2:
                with lock.write():
                    with guard:
                        state["w"] += 1
                        if state["w"] > 1 or state["r"] > 0:
                            bad.append("w")
                    with guard:
                        state["w"] -= 1
            else:
                with lock.read():
                    with lock.read():
                        with guard:
                            state["r"] += 1
                            if state["w"] > 0:
                                bad.append("r")
                        with guard:
                            state["r"] -= 1

    ts = [start(lambda s=s: work(s)) for s in range(8)]
    for t in ts:
        t.join(20)
    assert not any(t.is_alive() for t in ts)
    assert not bad
    assert lock.active_readers == 0 and lock.waiting_writers == 0 and not lock.writer_active
