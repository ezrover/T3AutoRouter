"""In-memory leaderboard."""
from bisect import bisect_left, insort


class Leaderboard:
    def __init__(self):
        self._scores = {}
        self._keys = []  # sorted (-score, player)

    def __len__(self):
        return len(self._scores)

    def set_score(self, player, score):
        """Add the player or replace their score."""
        old = self._scores.get(player)
        if old is not None:
            self._drop(player, old)
        self._scores[player] = score
        insort(self._keys, (-score, player))

    def _drop(self, player, score):
        i = bisect_left(self._keys, (-score, player))
        del self._keys[i]

    def remove(self, player):
        score = self._scores.pop(player)  # KeyError if absent
        self._drop(player, score)

    def score(self, player):
        return self._scores[player]

    def rank(self, player):
        """1 + number of players with a strictly higher score."""
        return 1 + bisect_left(self._keys, (-self._scores[player],))

    def top(self, k):
        """Up to k (player, score) pairs: score desc, then player asc."""
        return [(p, -ns) for ns, p in self._keys[:max(k, 0)]]

    def count_between(self, lo, hi):
        """Number of players with lo <= score <= hi."""
        if lo > hi:
            return 0
        return bisect_left(self._keys, (-lo + 1,)) - bisect_left(self._keys, (-hi,))
