import re

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_OPS = {"eq": "=", "ne": "!=", "gt": ">", "gte": ">=", "lt": "<", "lte": "<=", "like": "LIKE"}


def _ident(name):
    if not isinstance(name, str) or not _IDENT.match(name):
        raise ValueError(f"invalid identifier: {name!r}")
    return '"' + name + '"'


def _where(filters):
    if not filters:
        return "", []
    parts, params = [], []
    for key, value in filters.items():
        if not isinstance(key, str):
            raise ValueError("invalid filter key")
        col, op = key, "eq"
        if "__" in key:
            head, _, tail = key.rpartition("__")
            if tail in _OPS:
                col, op = head, tail
        c = _ident(col)
        if value is None:
            if op == "eq":
                parts.append(f"{c} IS NULL")
            elif op == "ne":
                parts.append(f"{c} IS NOT NULL")
            else:
                raise ValueError("None only valid with eq/ne")
        elif isinstance(value, (list, tuple, set, frozenset)):
            if op not in ("eq", "ne"):
                raise ValueError("collection only valid with eq/ne")
            vals = list(value)
            if not vals:
                if op == "eq":
                    parts.append("1 = 0")
                continue
            marks = ", ".join("?" for _ in vals)
            parts.append(f"{c} {'IN' if op == 'eq' else 'NOT IN'} ({marks})")
            params.extend(vals)
        else:
            parts.append(f"{c} {_OPS[op]} ?")
            params.append(value)
    if not parts:
        return "", params
    return " WHERE " + " AND ".join(parts), params


def build_select(table, columns=None, filters=None, order_by=None, limit=None):
    t = _ident(table)
    if columns is None:
        cols = "*"
    else:
        if not columns:
            raise ValueError("empty columns")
        cols = ", ".join(_ident(c) for c in columns)
    where, params = _where(filters)
    sql = f"SELECT {cols} FROM {t}{where}"
    if order_by:
        items = [order_by] if isinstance(order_by, str) else list(order_by)
        out = []
        for item in items:
            if not isinstance(item, str):
                raise ValueError("invalid order_by")
            desc = item.startswith("-")
            out.append(_ident(item[1:] if desc else item) + (" DESC" if desc else ""))
        sql += " ORDER BY " + ", ".join(out)
    if limit is not None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("invalid limit")
        sql += f" LIMIT {limit}"
    return sql, params


def build_count(table, filters=None):
    where, params = _where(filters)
    return f"SELECT COUNT(*) FROM {_ident(table)}{where}", params
