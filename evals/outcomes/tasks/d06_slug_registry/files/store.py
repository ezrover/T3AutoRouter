from registry import SlugRegistry


class ArticleStore:
    def __init__(self, max_len=20):
        self.slugs = SlugRegistry(max_len)
        self._titles = {}
        self._next = 1

    def create(self, title):
        aid = self._next
        self._next += 1
        self._titles[aid] = title
        self.slugs.claim(aid, title)
        return aid

    def retitle(self, aid, title):
        self._titles[aid] = title
        return self.slugs.claim(aid, title)

    def delete(self, aid):
        del self._titles[aid]
        self.slugs.release(aid)

    def slug_of(self, aid):
        return self.slugs.slug_of(aid)

    def by_slug(self, slug):
        aid = self.slugs.lookup(slug)
        return None if aid is None else (aid, self._titles[aid])
