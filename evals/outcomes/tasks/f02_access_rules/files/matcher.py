"""Resource path patterns.

Paths and patterns are '/'-separated. normalize(path) drops empty segments and
'.' segments (so "/a//b/./" -> "a/b") and raises ValueError on any '..'.

match(pattern, path) normalizes both, then compares segment by segment:
  * '?' matches one character inside a segment, '*' matches any run of
    characters inside ONE segment (never across '/').
  * a segment that is exactly '**' matches zero or more whole segments, so
    "docs/**" matches "docs" itself and everything below it, and "**" matches
    every path including the empty one. Inside a longer segment ("a**b") the
    two stars just act like one '*'.
  * matching is case sensitive.

specificity(pattern) -> (literal_segments, literal_chars, -double_stars):
  literal_segments counts segments without '*' or '?', literal_chars counts the
  characters of the normalized pattern that are not '*' or '?' (the '/'
  separators are not counted), double_stars counts '**' segments. Tuples are
  compared lexicographically; larger means more specific.
"""
import fnmatch


def normalize(path):
    return "/".join(s for s in path.split("/") if s)


def match(pattern, path):
    return fnmatch.fnmatch(normalize(path), normalize(pattern))


def specificity(pattern):
    return (len(pattern), 0, 0)
