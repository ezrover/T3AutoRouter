DEFAULTS = {
    "name": "app",
    "debug": False,
    "db": {"host": "localhost", "port": 5432, "options": {"ssl": False, "pool": [1, 5]}},
    "features": ["search", "export"],
    "limits": {"rate": 10},
}
