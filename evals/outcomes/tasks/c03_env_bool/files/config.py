import os


def get_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return bool(value)


def get_int(name, default=0):
    value = os.environ.get(name)
    if value is None:
        return default
    return int(value)
