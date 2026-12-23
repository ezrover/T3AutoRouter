"""Retry decisions.

Idempotent methods (GET, HEAD, PUT, DELETE, OPTIONS) may be retried; POST and
PATCH only when settings.retry_post. Responses with status 429, 502, 503 or
504 and TransientError are retryable; every other response is final.

delay(failures, settings, retry_after=None): seconds to wait before the next
attempt, where `failures` is the number of failed attempts so far (1 after the
first failure). The backoff is base * 2**(failures-1), limited to backoff_cap.
A usable Retry-After value (a string parseable as a float >= 0) can only make
the wait longer: result = max(backoff, retry_after), and this is NOT limited
by backoff_cap. Unparseable or negative values are ignored.
"""
RETRYABLE_STATUS = (429, 502, 503, 504)
SAFE_METHODS = ("GET", "HEAD", "PUT", "DELETE", "OPTIONS")


def method_allowed(method, settings):
    return method.upper() in SAFE_METHODS or settings.retry_post


def status_retryable(status):
    return status in RETRYABLE_STATUS


def delay(failures, settings, retry_after=None):
    backoff = min(settings.backoff_base * 2 ** (failures - 1), settings.backoff_cap)
    if retry_after is not None:
        try:
            ra = float(retry_after)
        except ValueError:
            ra = None
        if ra is not None and ra >= 0:
            backoff = max(backoff, ra)
    return backoff
