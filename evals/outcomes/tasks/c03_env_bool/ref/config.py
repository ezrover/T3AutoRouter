import os

_TRUE = {"true", "1", "yes", "on"}
_FALSE = {"false", "0", "no", "off"}


def get_bool(name, default=False):
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    v = value.strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    raise ValueError(f"invalid boolean for {name}: {value!r}")


def get_int(name, default=0):
    value = os.environ.get(name)
    if value is None:
        return default
    return int(value)
