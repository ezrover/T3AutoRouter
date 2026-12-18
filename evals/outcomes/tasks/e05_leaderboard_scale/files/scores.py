"""In-memory leaderboard."""


class Leaderboard:
    def __init__(self):
        self._scores = {}

    def __len__(self):
        return len(self._scores)

    def set_score(self, player, score):
        """Add the player or replace their score."""
        self._scores[player] = score

    def remove(self, player):
        del self._scores[player]  # KeyError if absent

    def score(self, player):
        return self._scores[player]

    def rank(self, player):
        """1 + number of players with a strictly higher score."""
        s = self._scores[player]
        return 1 + sum(1 for v in self._scores.values() if v > s)

    def top(self, k):
        """Up to k (player, score) pairs: score desc, then player asc."""
        ordered = sorted(self._scores.items(), key=lambda kv: (-kv[1], kv[0]))
        return ordered[:max(k, 0)]

    def count_between(self, lo, hi):
        """Number of players with lo <= score <= hi."""
        return sum(1 for v in self._scores.values() if lo <= v <= hi)
