import threading
from locks import RWLock
from registry import SettingsRegistry
from service import ConfigService


def test_basic_lock():
    lock = RWLock()
    assert lock.acquire_read()
    lock.release_read()
    assert lock.acquire_write(timeout=0)
    assert lock.writer_active
    lock.release_write()
    assert not lock.writer_active and lock.active_readers == 0


def test_service():
    svc = ConfigService(SettingsRegistry())
    svc.apply({"a": 1, "b": 2})
    assert svc.settings() == {"a": 1, "b": 2}
    assert svc.audit.entries() == ["apply:a,b"]


def test_readers_share():
    lock = RWLock()
    b = threading.Barrier(2, timeout=5)

    def r():
        with lock.read():
            b.wait()

    ts = [threading.Thread(target=r) for _ in range(2)]
    [t.start() for t in ts]
    [t.join(5) for t in ts]
    assert not any(t.is_alive() for t in ts)
