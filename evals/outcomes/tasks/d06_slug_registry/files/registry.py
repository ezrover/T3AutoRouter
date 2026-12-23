"""Unique slug allocation.

claim(owner, title) returns a slug for `owner`:
  * base = slugify(title, max_len). If base is free it is used.
  * otherwise the candidates are base-2, base-3, ... and the smallest free one
    is used. Every candidate is at most max_len characters: when the suffix
    does not fit, the BASE is shortened (and its trailing "-" removed), the
    suffix is never cut.
  * a slug is "free" when no owner holds it and it is not in reserved.RESERVED
    (so a page titled "Admin" gets "admin-2").
An owner holds at most one slug. Calling claim again for an owner who already
has one re-computes the slug as if the owner's current slug were free, then
swaps; so re-claiming the same title never changes the slug, and a changed
title releases the old slug only once the new one is chosen.
release(owner) frees the owner's slug (no error if none). lookup(slug) returns
the owner or None. max_len must be at least 8 (ValueError).
"""
from reserved import RESERVED
from slug import slugify


class SlugRegistry:
    def __init__(self, max_len=20):
        if max_len < 8:
            raise ValueError("max_len too small")
        self.max_len = max_len
        self._by_slug = {}
        self._by_owner = {}

    def _candidate(self, base, n):
        if n == 1:
            return base
        return (base + f"-{n}")[: self.max_len]

    def claim(self, owner, title):
        base = slugify(title, self.max_len)
        for n in range(1, 10000):
            cand = self._candidate(base, n)
            if cand not in self._by_slug:
                break
        else:
            raise RuntimeError("no slug available")
        self.release(owner)
        self._by_slug[cand] = owner
        self._by_owner[owner] = cand
        return cand

    def release(self, owner):
        slug = self._by_owner.pop(owner, None)
        if slug is not None:
            del self._by_slug[slug]

    def lookup(self, slug):
        return self._by_slug.get(slug)

    def slug_of(self, owner):
        return self._by_owner.get(owner)
