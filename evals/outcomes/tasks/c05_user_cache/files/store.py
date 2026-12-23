class UserStore:
    """In-memory stand-in for a database. Counts reads."""

    def __init__(self):
        self._users = {}
        self.reads = 0

    def insert(self, user_id, name, team):
        self._users[user_id] = {"id": user_id, "name": name, "team": team}

    def fetch(self, user_id):
        self.reads += 1
        u = self._users.get(user_id)
        return dict(u) if u else None

    def fetch_team(self, team):
        self.reads += 1
        return sorted((dict(u) for u in self._users.values() if u["team"] == team),
                      key=lambda u: u["id"])

    def update(self, user_id, **fields):
        self._users[user_id].update(fields)

    def remove(self, user_id):
        self._users.pop(user_id, None)
