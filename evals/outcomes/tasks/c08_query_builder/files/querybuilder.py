def _where(filters):
    if not filters:
        return ""
    parts = []
    for key, value in filters.items():
        parts.append(f"{key} = '{value}'")
    return " WHERE " + " AND ".join(parts)


def build_select(table, columns=None, filters=None, order_by=None, limit=None):
    cols = ", ".join(columns) if columns else "*"
    sql = f"SELECT {cols} FROM {table}" + _where(filters)
    if order_by:
        sql += f" ORDER BY {order_by}"
    if limit is not None:
        sql += f" LIMIT {limit}"
    return sql, []


def build_count(table, filters=None):
    return f"SELECT COUNT(*) FROM {table}" + _where(filters), []
