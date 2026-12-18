"""Client errors."""


class ApiError(Exception):
    def __init__(self, status, body=None, retry_after=None):
        super().__init__(f"HTTP {status}")
        self.status = status
        self.body = body
        self.retry_after = retry_after  # seconds, or None


class ApiTimeout(ApiError):
    def __init__(self):
        super().__init__(None)
