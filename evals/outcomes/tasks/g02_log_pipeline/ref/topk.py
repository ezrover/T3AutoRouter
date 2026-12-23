"""Most common words.

Words: lower-case the text, take runs of [a-z0-9'] ; strip apostrophes from both ends
of each run ("'hello'" -> "hello", "don't" stays, "''" is dropped). Words in the
stopword set are not counted.

WordCounter(stopwords=None)
  .add(line)        count the words of one line
  .add_many(lines)  add each line of an iterable
  .total            number of counted (non-stop) words so far, with repeats
  .top(k)           list of (word, count): count descending, then word ascending;
                    at most k items; k <= 0 gives []
  stopwords=None uses DEFAULT_STOPWORDS; an iterable given replaces it entirely
  (matched after lower-casing).

top_words(lines, k) -> WordCounter().add_many(lines) then top(k), same output
  format; existing callers keep working.
"""
import re

DEFAULT_STOPWORDS = frozenset({"the", "a", "an", "and", "or", "of", "to", "in", "is", "it"})
_WORD = re.compile(r"[a-z0-9']+")


class WordCounter:
    def __init__(self, stopwords=None):
        self._stop = DEFAULT_STOPWORDS if stopwords is None else frozenset(w.lower() for w in stopwords)
        self._counts = {}
        self.total = 0

    def add(self, line):
        for w in _WORD.findall(line.lower()):
            w = w.strip("'")
            if not w or w in self._stop:
                continue
            self._counts[w] = self._counts.get(w, 0) + 1
            self.total += 1

    def add_many(self, lines):
        for line in lines:
            self.add(line)

    def top(self, k):
        if k <= 0:
            return []
        return sorted(self._counts.items(), key=lambda kv: (-kv[1], kv[0]))[:k]


def top_words(lines, k):
    wc = WordCounter()
    wc.add_many(lines)
    return wc.top(k)
