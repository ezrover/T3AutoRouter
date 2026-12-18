"""Ambient tenant, carried in a ContextVar."""
from contextlib import contextmanager
from contextvars import ContextVar

_tenant = ContextVar("tenant", default=None)


def current_tenant():
    return _tenant.get()


@contextmanager
def use_tenant(name):
    token = _tenant.set(name)
    try:
        yield
    finally:
        _tenant.reset(token)
