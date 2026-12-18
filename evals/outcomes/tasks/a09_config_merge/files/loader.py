from defaults import DEFAULTS
from merge import deep_merge

_cache = {}


def load_config(overrides=None):
    key = repr(sorted((overrides or {}).items(), key=lambda kv: kv[0]))
    if key in _cache:
        return _cache[key]
    cfg = deep_merge(DEFAULTS, overrides or {})
    _cache[key] = cfg
    return cfg
