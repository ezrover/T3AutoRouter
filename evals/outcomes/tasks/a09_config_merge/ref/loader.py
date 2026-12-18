from defaults import DEFAULTS
from merge import deep_merge


def load_config(overrides=None):
    return deep_merge(DEFAULTS, overrides or {})
