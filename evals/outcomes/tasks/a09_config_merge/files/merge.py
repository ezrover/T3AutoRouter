def deep_merge(base, override):
    for k, v in override.items():
        if v is None:
            continue
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_merge(base[k], v)
        else:
            base[k] = v
    return base
