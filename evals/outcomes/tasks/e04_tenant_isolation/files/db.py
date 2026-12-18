"""Tiny in-memory table storage. Rows are plain dicts; callers get copies."""


class Table:
    def __init__(self):
        self._rows = {}
        self._next = 1

    def insert(self, row):
        row = dict(row, id=self._next)
        self._next += 1
        self._rows[row["id"]] = row
        return dict(row)

    def get(self, row_id):
        row = self._rows.get(row_id)
        return dict(row) if row else None

    def update(self, row_id, **fields):
        self._rows[row_id].update(fields)
        return dict(self._rows[row_id])

    def delete(self, row_id):
        self._rows.pop(row_id, None)

    def scan(self):
        """All rows ordered by id."""
        return [dict(self._rows[k]) for k in sorted(self._rows)]


class Database:
    def __init__(self):
        self._tables = {}

    def table(self, name):
        return self._tables.setdefault(name, Table())
