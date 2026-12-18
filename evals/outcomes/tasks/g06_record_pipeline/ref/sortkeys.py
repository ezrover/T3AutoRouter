"""Natural ordering ("item2" before "item10").

natural_key(s) -> tuple
  Split s into alternating text and number parts, always starting and ending with a
  text part (possibly ""): "a10b" -> ("a", 10, "b"), "7" -> ("", 7, ""), "ab" -> ("ab",).
  A number part is a maximal run of ASCII digits 0-9, as an int (so "007" -> 7).
  Text parts are casefolded. Any other character, including non-ASCII digits and
  characters such as superscripts, is plain text.

natural_sorted(items, key=None, reverse=False) -> list
  Sort by natural_key of the string (key(item) if key is given, else item). Strings
  with equal natural keys ("a01", "a1", "A1") are ordered by the plain string
  comparison of the original strings. reverse=True gives exactly the reverse of the
  ascending order (equal strings keep their input order). The input is not changed.
"""
import re

_SPLIT = re.compile(r"([0-9]+)")


def natural_key(s):
    parts = _SPLIT.split(s)
    return tuple(int(p) if i % 2 else p.casefold() for i, p in enumerate(parts))


def natural_sorted(items, key=None, reverse=False):
    def k(x):
        s = key(x) if key else x
        return (natural_key(s), s)
    return sorted(items, key=k, reverse=reverse)
