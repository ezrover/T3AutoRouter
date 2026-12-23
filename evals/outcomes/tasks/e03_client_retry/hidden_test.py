import pytest
from clock import FakeClock
from client import ApiClient
from errors import ApiError, ApiTimeout
from resources import UserApi
from retry import RetryPolicy
from transport import Response, Timeout, Transport


class Script(Transport):
    def __init__(self, clock, *items, cost=0.0):
        self.items = list(items)
        self.calls = []
        self.clock = clock
        self.cost = cost

    def send(self, method, path, body=None, headers=None):
        self.calls.append((method, path, body, headers))
        self.clock.t += self.cost
        it = self.items.pop(0)
        if isinstance(it, Exception):
            raise it
        return it


def R(status, **h):
    return Response(status, "b%d" % status, h)


def setup(*items, retry=RetryPolicy(), cost=0.0, on_retry=None):
    clk = FakeClock()
    t = Script(clk, *items, cost=cost)
    return ApiClient(t, clk, retry, on_retry), t, clk


def test_backoff_sequence_and_success():
    c, t, clk = setup(R(503), R(502), Timeout(), Response(200, "ok"),
                      retry=RetryPolicy(max_attempts=5, base_delay=1, factor=3, max_delay=5))
    assert c.get("/x") == "ok"
    assert clk.sleeps == [1, 3, 5]
    assert len(t.calls) == 4


def test_exhaust_raises_last_with_attempts():
    c2, t2, clk2 = setup(R(503), R(504), R(502), retry=RetryPolicy(max_attempts=3))
    with pytest.raises(ApiError) as e:
        c2.get("/x")
    assert e.value.status == 502 and e.value.attempts == 3
    assert clk2.sleeps == [0.5, 1.0]


def test_default_policy_four_attempts():
    c, t, clk = setup(R(503), R(503), R(503), R(503))
    with pytest.raises(ApiError) as e:
        c.get("/x")
    assert e.value.attempts == 4 and clk.sleeps == [0.5, 1.0, 2.0]


def test_timeout_final_is_apitimeout():
    c, t, _ = setup(Timeout(), Timeout(), retry=RetryPolicy(max_attempts=2))
    with pytest.raises(ApiTimeout) as e:
        c.get("/x")
    assert e.value.attempts == 2


@pytest.mark.parametrize("status", [400, 401, 404, 409, 500, 501])
def test_non_retryable(status):
    c, t, clk = setup(R(status))
    with pytest.raises(ApiError) as e:
        c.get("/x")
    assert e.value.attempts == 1 and clk.sleeps == [] and len(t.calls) == 1


def test_no_policy_no_retry_and_attempts_set():
    clk = FakeClock()
    t = Script(clk, R(503))
    with pytest.raises(ApiError) as e:
        ApiClient(t, clk).get("/x")
    assert e.value.attempts == 1 and len(t.calls) == 1


def test_retry_after_header():
    c, t, clk = setup(R(429, **{"Retry-After": "20"}), R(429, **{"Retry-After": "0.1"}),
                      Response(200, 1),
                      retry=RetryPolicy(max_attempts=4, base_delay=1, factor=2, max_delay=4))
    assert c.get("/x") == 1
    assert clk.sleeps == [20.0, 2]


def test_post_requires_idempotency_key():
    c, t, clk = setup(R(503), Response(200, 1))
    with pytest.raises(ApiError) as e:
        c.post("/x", {"a": 1})
    assert e.value.attempts == 1 and len(t.calls) == 1
    c, t, clk = setup(R(503), R(503), Response(200, 1))
    assert c.post("/x", {"a": 1}, idempotency_key="k") == 1
    assert [call[3] for call in t.calls] == [{"Idempotency-Key": "k"}] * 3
    assert all(call[2] == {"a": 1} for call in t.calls)


def test_deadline_gives_up_without_sleeping():
    c, t, clk = setup(R(503), R(503), R(503), R(503),
                      retry=RetryPolicy(max_attempts=10, base_delay=1, factor=2, max_delay=100),
                      cost=0.5)
    with pytest.raises(ApiError) as e:
        c.get("/x", deadline=5.0)
    # t=.5 fail1 sleep 1 (1.5) ; call -> 2.0 fail2 sleep 2 (4.0); call -> 4.5 fail3, delay 4 -> 8.5 > 5
    assert clk.sleeps == [1, 2]
    assert e.value.attempts == 3


def test_deadline_boundary_is_inclusive():
    c, t, clk = setup(R(503), Response(200, 7), retry=RetryPolicy(base_delay=1))
    assert c.get("/x", deadline=1.0) == 7
    assert clk.sleeps == [1]


def test_deadline_with_retry_after():
    c, t, clk = setup(R(429, **{"Retry-After": "10"}), Response(200, 1))
    with pytest.raises(ApiError):
        c.get("/x", deadline=9)
    assert clk.sleeps == []


def test_on_retry_called_before_sleep():
    seen = []
    clk = FakeClock()

    def cb(attempt, err, delay):
        seen.append((attempt, err.status, delay, list(clk.sleeps)))

    c, t, clk2 = setup(R(502), R(503), Response(200, 1), on_retry=cb)
    c.clock = clk
    t.clock = clk
    assert c.get("/x") == 1
    assert seen == [(1, 502, 0.5, []), (2, 503, 1.0, [0.5])]


def test_create_user_same_key_each_attempt():
    keys = iter(["k1", "k2"])
    clk = FakeClock()
    t = Script(clk, R(503), Timeout(), Response(201, {"id": 5}))
    api = UserApi(ApiClient(t, clk, RetryPolicy()), key_factory=lambda: next(keys))
    assert api.create_user("bob") == {"id": 5}
    assert [c[3]["Idempotency-Key"] for c in t.calls] == ["k1"] * 3
    t.items = [Response(201, {"id": 6})]
    api.create_user("amy")
    assert t.calls[-1][3]["Idempotency-Key"] == "k2"


def test_default_key_factory_unique():
    clk = FakeClock()
    t = Script(clk, Response(201, 1), Response(201, 2))
    api = UserApi(ApiClient(t, clk))
    api.create_user("a"); api.create_user("b")
    k = [c[3]["Idempotency-Key"] for c in t.calls]
    assert k[0] != k[1] and all(isinstance(x, str) and x for x in k)
