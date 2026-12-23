import pytest
from keyed import KeyedExecutor
from pool import ThreadPool


def test_results_and_errors():
    ex = KeyedExecutor(ThreadPool(2))
    f1 = ex.submit("a", lambda x: x * 2, 21)
    f2 = ex.submit("a", lambda: 1 / 0)
    assert f1.result(5) == 42
    with pytest.raises(ZeroDivisionError):
        f2.result(5)
    ex.shutdown()
    assert ex.stats.snapshot() == {"submitted": 2, "completed": 1, "failed": 1}


def test_submit_after_shutdown():
    ex = KeyedExecutor(ThreadPool(1))
    ex.shutdown()
    with pytest.raises(RuntimeError):
        ex.submit("a", lambda: 1)
