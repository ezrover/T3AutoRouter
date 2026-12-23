"""request(): call a transport with retries.

request(transport, method, url, env, sleep, **overrides) -> Response
`transport(method, url)` returns a Response or raises TransientError. Settings
come from settings.load(env, **overrides). At most retries+1 attempts are made.
Between two attempts we call sleep(seconds) with policy.delay(...); we never
sleep after the final attempt. If settings.deadline is not None and the total
time already slept plus the next delay would exceed it, we stop at once
(without sleeping). When attempts run out or we stop, the last retryable
Response is returned, or the last TransientError is raised. A method that may
not be retried (policy.method_allowed) is attempted exactly once.
"""
import policy
from settings import load
from transport import TransientError


def request(transport, method, url, env, sleep, **overrides):
    s = load(env, **overrides)
    attempts = s.retries + 1 if policy.method_allowed(method, s) else 1
    slept = 0.0
    failures = 0
    while True:
        failures += 1
        try:
            resp = transport(method, url)
            if not policy.status_retryable(resp.status):
                return resp
            retry_after = resp.headers.get("Retry-After")
            err = None
        except TransientError as e:
            resp, err, retry_after = None, e, None
        wait = policy.delay(failures, s, retry_after)
        if failures >= attempts:
            sleep(wait)
            if err:
                raise err
            return resp
        if s.deadline is not None and slept + wait > s.deadline:
            if err:
                raise err
            return resp
        sleep(wait)
        slept += wait
