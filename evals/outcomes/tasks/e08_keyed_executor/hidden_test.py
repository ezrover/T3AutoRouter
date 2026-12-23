import threading
import pytest
from keyed import KeyedExecutor
from pool import ThreadPool

T = 5


def test_same_key_runs_in_order_and_not_overlapping():
    ex = KeyedExecutor(ThreadPool(4))
    log, inflight, bad = [], {}, []
    lock = threading.Lock()

    def task(k, i):
        with lock:
            inflight[k] = inflight.get(k, 0) + 1
            if inflight[k] > 1:
                bad.append((k, i))
        with lock:
            log.append((k, i))
            inflight[k] -= 1

    for i in range(30):
        for k in range(20):
            ex.submit(k, task, k, i)
    ex.shutdown()
    assert not bad
    for k in range(20):
        assert [i for kk, i in log if kk == k] == list(range(30))
    assert ex.stats.snapshot() == {"submitted": 600, "completed": 600, "failed": 0}
    assert ex.active_keys() == set()


def test_blocked_key_does_not_hold_workers():
    ex = KeyedExecutor(ThreadPool(2))
    gate, b_done = threading.Event(), threading.Event()
    order = []
    ex.submit("a", lambda: (gate.wait(T), order.append("a1")))
    ex.submit("a", lambda: order.append("a2"))
    ex.submit("a", lambda: order.append("a3"))
    ex.submit("b", lambda: (order.append("b1"), b_done.set()))
    assert b_done.wait(T), "b starved behind a's queued tasks"
    assert order == ["b1"]
    gate.set()
    ex.shutdown()
    assert order == ["b1", "a1", "a2", "a3"]


def test_failure_does_not_block_successors():
    ex = KeyedExecutor(ThreadPool(1))
    f1 = ex.submit("k", lambda: 1 / 0)
    f2 = ex.submit("k", lambda: "ok")
    assert f2.result(T) == "ok"
    with pytest.raises(ZeroDivisionError):
        f1.result(T)
    ex.shutdown()
    assert ex.stats.snapshot() == {"submitted": 2, "completed": 1, "failed": 1}


def test_parallelism_bounded_by_pool_size():
    ex = KeyedExecutor(ThreadPool(2))
    cond = threading.Condition()
    state = {"running": 0, "max": 0}
    release = threading.Event()

    def task():
        with cond:
            state["running"] += 1
            state["max"] = max(state["max"], state["running"])
            cond.notify_all()
        release.wait(T)
        with cond:
            state["running"] -= 1

    for k in range(4):
        ex.submit(k, task)
    with cond:
        assert cond.wait_for(lambda: state["running"] == 2, T)
    release.wait(0.05)  # give a wrongly-unbounded implementation time to overshoot
    assert state["max"] == 2
    release.set()
    ex.shutdown()
    assert state["max"] == 2


def test_different_keys_run_concurrently():
    ex = KeyedExecutor(ThreadPool(3))
    barrier = threading.Barrier(3, timeout=T)
    futs = [ex.submit(k, barrier.wait) for k in "xyz"]
    for f in futs:
        f.result(T)
    ex.shutdown()


def test_active_keys_tracking():
    ex = KeyedExecutor(ThreadPool(2))
    gate = threading.Event()
    started = threading.Event()
    ex.submit("a", lambda: (started.set(), gate.wait(T)))
    ex.submit("a", lambda: None)
    ex.submit("b", lambda: None)
    assert started.wait(T)
    assert "a" in ex.active_keys()
    gate.set()
    ex.shutdown()
    assert ex.active_keys() == set()


def test_submit_from_inside_task_same_key_runs_after():
    ex = KeyedExecutor(ThreadPool(2))
    order = []
    inner = []
    submitted = threading.Event()

    def outer():
        inner.append(ex.submit("k", lambda: order.append("inner")))
        order.append("outer-end")
        submitted.set()

    ex.submit("k", outer)
    assert submitted.wait(T)
    ex.shutdown()
    assert order == ["outer-end", "inner"]
    assert inner[0].done()


def test_submit_during_shutdown_from_task_raises():
    ex = KeyedExecutor(ThreadPool(2))
    gate, entered = threading.Event(), threading.Event()
    result = []

    def task():
        entered.set()
        gate.wait(T)
        try:
            ex.submit("k", lambda: None)
        except RuntimeError:
            result.append("raised")

    ex.submit("k", task)
    assert entered.wait(T)
    t = threading.Thread(target=ex.shutdown)
    t.start()
    # shutdown(wait=True) must be blocked on the running task
    t.join(0.05)
    assert t.is_alive()
    # once shutdown has been called, submit raises (wait until it has been called)
    for _ in range(1000):
        try:
            ex.submit("z", lambda: None)
        except RuntimeError:
            break
        threading.Event().wait(0.002)
    else:
        pytest.fail("submit never started raising")
    gate.set()
    t.join(T)
    assert not t.is_alive()
    assert result == ["raised"]


def test_shutdown_nowait_still_runs_everything():
    ex = KeyedExecutor(ThreadPool(2))
    gate = threading.Event()
    done = []
    futs = [ex.submit("a", lambda i=i: (gate.wait(T), done.append(i))) for i in range(5)]
    ex.shutdown(wait=False)
    with pytest.raises(RuntimeError):
        ex.submit("a", lambda: None)
    gate.set()
    for f in futs:
        f.result(T)
    assert done == [0, 1, 2, 3, 4]


def test_future_results_and_stats_with_mixed_outcomes():
    ex = KeyedExecutor(ThreadPool(3))
    futs = [ex.submit(i % 3, (lambda i=i: 1 // (i % 4))) for i in range(12)]
    ex.shutdown()
    ok = sum(1 for f in futs if f.exception() is None)
    assert ex.stats.snapshot() == {"submitted": 12, "completed": ok, "failed": 12 - ok}
    assert ok == 9
