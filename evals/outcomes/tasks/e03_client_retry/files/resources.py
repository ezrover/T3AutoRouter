"""Typed helpers over ApiClient."""


class UserApi:
    def __init__(self, client, key_factory=None):
        self.client = client
        self.key_factory = key_factory

    def get_user(self, user_id):
        return self.client.get(f"/users/{user_id}")

    def create_user(self, name):
        return self.client.post("/users", {"name": name})
