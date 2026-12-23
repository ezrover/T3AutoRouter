"""Thin API client over a Transport."""
from clock import RealClock
from errors import ApiError, ApiTimeout
from transport import Timeout

RETRY_STATUSES = (429, 502, 503, 504)


def _retry_after(resp):
    for k, v in resp.headers.items():
        if k.lower() == "retry-after":
            try:
                return float(v)
            except (TypeError, ValueError):
                return None
    return None


class ApiClient:
    def __init__(self, transport, clock=None, retry=None, on_retry=None):
        self.transport = transport
        self.clock = clock or RealClock()
        self.retry = retry
        self.on_retry = on_retry

    def get(self, path, deadline=None):
        return self._call("GET", path, None, {}, deadline, True)

    def post(self, path, body, idempotency_key=None, deadline=None):
        headers = {}
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        return self._call("POST", path, body, headers, deadline, idempotency_key is not None)

    def _once(self, method, path, body, headers):
        try:
            resp = self.transport.send(method, path, body, dict(headers))
        except Timeout:
            raise ApiTimeout()
        if resp.status >= 400:
            raise ApiError(resp.status, resp.body, _retry_after(resp))
        return resp.body

    def _call(self, method, path, body, headers, deadline, may_retry):
        start = self.clock.now()
        attempt = 0
        while True:
            attempt += 1
            try:
                return self._once(method, path, body, headers)
            except ApiError as err:
                err.attempts = attempt
                pol = self.retry
                if (pol is None or not may_retry or attempt >= pol.max_attempts
                        or not (isinstance(err, ApiTimeout) or err.status in RETRY_STATUSES)):
                    raise
                delay = min(pol.max_delay, pol.base_delay * pol.factor ** (attempt - 1))
                if err.retry_after is not None:
                    delay = max(delay, err.retry_after)
                if deadline is not None and self.clock.now() + delay > start + deadline:
                    raise
                if self.on_retry is not None:
                    self.on_retry(attempt, err, delay)
                self.clock.sleep(delay)
