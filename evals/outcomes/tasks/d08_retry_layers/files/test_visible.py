import pytest
from client import request
from settings import load
from transport import Response, TransientError


def scripted(*items):
    it = iter(items)

    def t(method, url):
        x = next(it)
        if isinstance(x, Exception):
            raise x
        return x
    return t


def test_defaults():
    s = load({})
    assert (s.retries, s.backoff_base, s.retry_post) == (3, 0.5, False)


def test_env_and_override():
    assert load({"HTTP_RETRIES": "5"}).retries == 5
    assert load({"HTTP_RETRIES": "5"}, retries=2).retries == 2


def test_success_no_sleep():
    sl = []
    r = request(scripted(Response(200)), "GET", "u", {}, sl.append)
    assert r.status == 200 and sl == []


def test_retry_then_ok():
    sl = []
    r = request(scripted(Response(503), Response(200)), "GET", "u", {}, sl.append)
    assert r.status == 200 and len(sl) == 1
