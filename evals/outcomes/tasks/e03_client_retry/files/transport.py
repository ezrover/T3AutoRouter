"""Transport interface. Real implementations are not part of this module."""
from dataclasses import dataclass, field


class Timeout(Exception):
    """Raised by a transport when the request timed out."""


@dataclass
class Response:
    status: int
    body: object = None
    headers: dict = field(default_factory=dict)


class Transport:
    def send(self, method, path, body=None, headers=None):
        """Return a Response (any status) or raise Timeout."""
        raise NotImplementedError
