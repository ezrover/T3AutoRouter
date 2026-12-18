"""Thin API client over a Transport."""
from clock import RealClock
from errors import ApiError, ApiTimeout
from transport import Timeout


class ApiClient:
    def __init__(self, transport):
        self.transport = transport

    def get(self, path):
        return self._call("GET", path, None, {})

    def post(self, path, body, idempotency_key=None):
        headers = {}
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        return self._call("POST", path, body, headers)

    def _call(self, method, path, body, headers):
        try:
            resp = self.transport.send(method, path, body, dict(headers))
        except Timeout:
            raise ApiTimeout()
        if resp.status >= 400:
            raise ApiError(resp.status, resp.body)
        return resp.body
