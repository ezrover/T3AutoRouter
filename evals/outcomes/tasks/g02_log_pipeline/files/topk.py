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


def top_words(lines, k):
    counts = {}
    for line in lines:
        for w in re.findall(r"[A-Za-z0-9']+", line.lower()):
            if w in DEFAULT_STOPWORDS:
                continue
            counts[w] = counts.get(w, 0) + 1
    return sorted(counts.items(), key=lambda kv: -kv[1])[:k]
