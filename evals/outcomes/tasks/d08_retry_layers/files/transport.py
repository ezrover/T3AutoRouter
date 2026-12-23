class TransientError(Exception):
    """Network-level failure that may succeed if tried again."""


class Response:
    def __init__(self, status, headers=None):
        self.status = status
        self.headers = dict(headers or {})
