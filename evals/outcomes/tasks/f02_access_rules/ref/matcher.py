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


def normalize(path):
    out = []
    for s in path.split("/"):
        if s in ("", "."):
            continue
        if s == "..":
            raise ValueError("'..' not allowed in " + repr(path))
        out.append(s)
    return "/".join(out)


def _seg(p, s):
    i = j = 0
    star = -1
    mark = 0
    while j < len(s):
        if i < len(p) and (p[i] == "?" or p[i] == s[j]) and p[i] != "*":
            i += 1
            j += 1
        elif i < len(p) and p[i] == "*":
            star, mark = i, j
            i += 1
        elif star >= 0:
            i = star + 1
            mark += 1
            j = mark
        else:
            return False
    while i < len(p) and p[i] == "*":
        i += 1
    return i == len(p)


def match(pattern, path):
    ps = [x for x in normalize(pattern).split("/") if x]
    ss = [x for x in normalize(path).split("/") if x]

    def go(i, j):
        if i == len(ps):
            return j == len(ss)
        if ps[i] == "**":
            return any(go(i + 1, k) for k in range(j, len(ss) + 1))
        return j < len(ss) and _seg(ps[i], ss[j]) and go(i + 1, j + 1)

    return go(0, 0)


def specificity(pattern):
    segs = [x for x in normalize(pattern).split("/") if x]
    lit = sum(1 for x in segs if "*" not in x and "?" not in x)
    chars = sum(1 for x in segs for c in x if c not in "*?")
    dstar = sum(1 for x in segs if x == "**")
    return (lit, chars, -dstar)
