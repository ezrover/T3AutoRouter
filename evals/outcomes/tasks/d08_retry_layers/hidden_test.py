import pytest
from client import request
from settings import load
from transport import Response, TransientError
import policy


class T:
    def __init__(self, *items):
        self.items, self.calls = list(items), 0

    def __call__(self, method, url):
        self.calls += 1
        x = self.items.pop(0) if len(self.items) > 1 else self.items[0]
        if isinstance(x, Exception):
            raise x
        return x


def run(t, method="GET", env=None, **ov):
    sl = []
    try:
        r = request(t, method, "u", env or {}, sl.append, **ov)
        return r, sl, None
    except TransientError as e:
        return None, sl, e


def test_retries_zero_from_env_and_override():
    assert load({"HTTP_RETRIES": "0"}).retries == 0
    assert load({"HTTP_RETRIES": "7"}, retries=0).retries == 0
    t = T(Response(503))
    r, sl, _ = run(t, env={"HTTP_RETRIES": "0"})
    assert t.calls == 1 and sl == [] and r.status == 503


def test_override_none_means_not_given():
    s = load({"HTTP_RETRIES": "5"}, retries=None, timeout=None)
    assert s.retries == 5 and s.timeout == 30.0


def test_empty_env_is_unset():
    s = load({"HTTP_RETRIES": "", "HTTP_TIMEOUT": "", "HTTP_RETRY_POST": ""})
    assert (s.retries, s.timeout, s.retry_post) == (3, 30.0, False)


@pytest.mark.parametrize("text,want", [("1", True), ("TRUE", True), ("Yes", True),
                                       ("0", False), ("false", False), ("No", False)])
def test_retry_post_env(text, want):
    assert load({"HTTP_RETRY_POST": text}).retry_post is want


def test_retry_post_override_false_beats_env_true():
    assert load({"HTTP_RETRY_POST": "yes"}, retry_post=False).retry_post is False
    assert load({}, retry_post=True).retry_post is True


def test_timeout_and_deadline_parsing():
    assert load({"HTTP_TIMEOUT": "none"}).timeout is None
    assert load({"HTTP_TIMEOUT": "0"}).timeout is None
    assert load({}, timeout=0).timeout is None
    assert load({"HTTP_TIMEOUT": "2.5"}).timeout == 2.5
    assert load({"HTTP_DEADLINE": "none"}).deadline is None
    assert load({"HTTP_DEADLINE": "0"}).deadline == 0.0
    assert load({}, deadline=0.0).deadline == 0.0
    assert load({"HTTP_DEADLINE": "5"}, deadline=9).deadline == 9


@pytest.mark.parametrize("env", [{"HTTP_RETRIES": "-1"}, {"HTTP_RETRIES": "x"}, {"HTTP_RETRY_POST": "maybe"},
                                 {"HTTP_BACKOFF_BASE": "0"}, {"HTTP_BACKOFF_CAP": "-2"}])
def test_invalid_env(env):
    with pytest.raises(ValueError):
        load(env)


def test_unknown_override():
    with pytest.raises(TypeError):
        load({}, retrys=1)


def test_backoff_sequence_and_cap():
    s = load({})
    assert [policy.delay(n, s) for n in range(1, 7)] == [0.5, 1.0, 2.0, 4.0, 8.0, 8.0]
    s2 = load({}, backoff_base=3, backoff_cap=5)
    assert policy.delay(1, s2) == 3 and policy.delay(2, s2) == 5


def test_retry_after_rules():
    s = load({})
    assert policy.delay(1, s, "30") == 30.0           # not capped
    assert policy.delay(3, s, "1") == 2.0             # only lengthens
    assert policy.delay(1, s, "abc") == 0.5
    assert policy.delay(1, s, "-4") == 0.5
    assert policy.delay(1, s, "0") == 0.5


def test_sleep_sequence_all_failures_no_sleep_after_last():
    t = T(Response(503))
    r, sl, _ = run(t)
    assert t.calls == 4 and sl == [0.5, 1.0, 2.0] and r.status == 503


def test_transient_errors_exhaust_and_raise_last():
    errs = [TransientError("a"), TransientError("b"), TransientError("c"), TransientError("d")]
    t = T(*errs)
    r, sl, e = run(t, retries=2)
    assert e is errs[2] and sl == [0.5, 1.0] and t.calls == 3


def test_recovers_after_transient_and_status():
    t = T(TransientError("x"), Response(429, {"Retry-After": "20"}), Response(200))
    r, sl, _ = run(t)
    assert r.status == 200 and sl == [0.5, 20.0]


def test_non_retryable_status_returned_immediately():
    for st in (200, 404, 500, 501):
        t = T(Response(st))
        r, sl, _ = run(t)
        assert r.status == st and t.calls == 1 and sl == []


def test_post_not_retried_unless_enabled():
    t = T(Response(503))
    r, sl, _ = run(t, "POST", env={"HTTP_RETRY_POST": "false"})
    assert t.calls == 1 and sl == []
    t = T(Response(503))
    r, sl, _ = run(t, "POST", env={"HTTP_RETRY_POST": "true"}, retries=1)
    assert t.calls == 2 and sl == [0.5]
    t = T(TransientError("x"))
    r, sl, e = run(t, "PATCH")
    assert t.calls == 1 and e is not None


def test_deadline_stops_before_overlong_sleep():
    t = T(Response(503))
    r, sl, _ = run(t, deadline=1.5)       # waits 0.5, 1.0 fit exactly; 2.0 does not
    assert sl == [0.5, 1.0] and t.calls == 3 and r.status == 503


def test_deadline_zero_means_no_waiting():
    t = T(TransientError("x"))
    r, sl, e = run(t, deadline=0)
    assert t.calls == 1 and sl == [] and e is not None


def test_deadline_counts_retry_after():
    t = T(Response(429, {"Retry-After": "10"}), Response(200))
    r, sl, _ = run(t, deadline=5)
    assert sl == [] and r.status == 429
