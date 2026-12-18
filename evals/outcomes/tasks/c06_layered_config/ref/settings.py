import configparser
import os


def _coerce(raw):
    s = raw.strip()
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return s


def load_config(paths, env=None, prefix="APP_"):
    if env is None:
        env = os.environ
    result = {}
    for path in paths:
        if not os.path.exists(path):
            continue
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(path)
        for section in parser.sections():
            dest = result.setdefault(section.lower(), {})
            for key, value in parser[section].items():
                dest[key.lower()] = _coerce(value)
    for name, value in env.items():
        if not name.startswith(prefix):
            continue
        rest = name[len(prefix):]
        if "__" not in rest:
            continue
        section, key = rest.split("__", 1)
        if not section or not key:
            continue
        result.setdefault(section.lower(), {})[key.lower()] = _coerce(value)
    return result
