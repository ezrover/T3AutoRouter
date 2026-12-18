"""Profile lookups on top of the cache."""


class ProfileService:
    def __init__(self, cache):
        self.cache = cache

    def get_profile(self, user_id):
        return self.cache.get(user_id)

    def get_profiles(self, user_ids):
        return {u: self.cache.get(u) for u in user_ids}

    def refresh(self, user_id):
        self.cache.invalidate(user_id)
        return self.cache.get(user_id)
