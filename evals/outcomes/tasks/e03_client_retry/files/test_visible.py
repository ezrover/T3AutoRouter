import pytest
from client import ApiClient
from errors import ApiError, ApiTimeout
from resources import UserApi
from transport import Response, Timeout, Transport


class Script(Transport):
    def __init__(self, *items):
        self.items = list(items)
        self.calls = []

    def send(self, method, path, body=None, headers=None):
        self.calls.append((method, path, body, headers))
        it = self.items.pop(0)
        if isinstance(it, Exception):
            raise it
        return it


def test_ok():
    t = Script(Response(200, {"id": 1}))
    assert UserApi(ApiClient(t)).get_user(1) == {"id": 1}


def test_error():
    with pytest.raises(ApiError) as e:
        ApiClient(Script(Response(503, "x"))).get("/a")
    assert e.value.status == 503


def test_timeout():
    with pytest.raises(ApiTimeout):
        ApiClient(Script(Timeout())).get("/a")
