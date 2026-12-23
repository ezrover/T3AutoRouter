"""Typed access to parsed query parameters.

coerce(params, schema) -> dict
  params is the result of parse.parse_qs; schema maps names to a type:
    int   decimal text matching -?[0-9]+ only (no "+", spaces, "1_0", "1.0");
    bool  "true" or "false" in any letter case, or "1" / "0";
    str   any string;
    [T]   a list of T (T one of the three above).
  Names missing from params are left out of the result. Names in params but not
  in schema raise ValueError("unknown parameter NAME") (smallest NAME first).
  A scalar type given a list or a dict raises ValueError("NAME: given more than
  once or nested"); a list type given one string gives a one-item list, given a
  list converts every item, given a dict raises the same error. A value that
  does not convert raises ValueError("NAME: bad int") / ("NAME: bad bool"). The
  name in the message is the schema name; for list items it is the same name.
  Checks run over schema names in sorted order, after the unknown-name check.
"""


import re

_INT = re.compile(r"-?[0-9]+")


def _conv(t, s, name):
    if t is int:
        if not _INT.fullmatch(s):
            raise ValueError(f"{name}: bad int")
        return int(s)
    if t is bool:
        low = s.lower()
        if low in ("true", "1"):
            return True
        if low in ("false", "0"):
            return False
        raise ValueError(f"{name}: bad bool")
    return s


def coerce(params, schema):
    unknown = sorted(set(params) - set(schema))
    if unknown:
        raise ValueError(f"unknown parameter {unknown[0]}")
    out = {}
    for name in sorted(schema):
        if name not in params:
            continue
        t, v = schema[name], params[name]
        if isinstance(v, dict) or (isinstance(v, list) and not isinstance(t, list)):
            raise ValueError(f"{name}: given more than once or nested")
        if isinstance(t, list):
            items = v if isinstance(v, list) else [v]
            out[name] = [_conv(t[0], x, name) for x in items]
        else:
            out[name] = _conv(t, v, name)
    return out
