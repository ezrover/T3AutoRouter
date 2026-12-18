class UserService:
    def __init__(self, store, cache):
        self.store = store
        self.cache = cache

    def get_user(self, user_id):
        key = ("user", user_id)
        if key in self.cache:
            return self.cache.get(key)
        user = self.store.fetch(user_id)
        self.cache.set(key, user)
        return user

    def list_team(self, team):
        key = ("team", team)
        if key in self.cache:
            return self.cache.get(key)
        users = self.store.fetch_team(team)
        self.cache.set(key, users)
        return users

    def update_user(self, user_id, **fields):
        old = self.store.fetch(user_id)
        self.store.update(user_id, **fields)
        self.cache.delete(("user", user_id))
        if old:
            self.cache.delete(("team", old["team"]))
        self.cache.delete(("team", fields.get("team")))

    def delete_user(self, user_id):
        old = self.store.fetch(user_id)
        self.store.remove(user_id)
        self.cache.delete(("user", user_id))
        if old:
            self.cache.delete(("team", old["team"]))
