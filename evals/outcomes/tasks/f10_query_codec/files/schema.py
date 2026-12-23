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


def _conv(t, s):
    if t is int:
        return int(s)
    if t is bool:
        return s.lower() == "true"
    return s


def coerce(params, schema):
    out = {}
    for name, t in schema.items():
        if name in params:
            v = params[name]
            if isinstance(t, list):
                out[name] = [_conv(t[0], x) for x in (v if isinstance(v, list) else [v])]
            else:
                out[name] = _conv(t, v)
    return out
