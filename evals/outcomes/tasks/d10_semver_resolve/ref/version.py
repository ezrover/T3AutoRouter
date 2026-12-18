"""Semantic versions.

Syntax: MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]. MAJOR/MINOR/PATCH are
non-negative integers without leading zeros ("0" is fine, "01" is not).
PRERELEASE is dot-separated identifiers of [0-9A-Za-z-]; numeric identifiers
(digits only) have no leading zeros. BUILD (dot-separated [0-9A-Za-z-]+) is
ignored for ordering AND equality. Bad syntax raises ValueError.

Ordering (SemVer 2.0): compare major, minor, patch numerically. A version with
a prerelease is lower than the same version without. Prerelease identifiers are
compared left to right: two numeric ones numerically; two alphanumeric ones by
ASCII order; a numeric identifier is lower than an alphanumeric one; if all
shared identifiers are equal the version with fewer identifiers is lower.
"""
import re

_CORE = r"(0|[1-9]\d*)"
_ID = r"[0-9A-Za-z-]+"
_RE = re.compile(rf"^{_CORE}\.{_CORE}\.{_CORE}(?:-({_ID}(?:\.{_ID})*))?(?:\+({_ID}(?:\.{_ID})*))?$")


class Version:
    def __init__(self, text: str):
        m = _RE.match(text)
        if not m:
            raise ValueError(f"bad version {text!r}")
        self.major, self.minor, self.patch = (int(m.group(i)) for i in (1, 2, 3))
        self.pre = tuple(m.group(4).split(".")) if m.group(4) else ()
        for ident in self.pre:
            if ident.isdigit() and len(ident) > 1 and ident[0] == "0":
                raise ValueError(f"bad prerelease {ident!r}")
        self.build = m.group(5) or ""
        self.text = text

    @property
    def core(self):
        return (self.major, self.minor, self.patch)

    def _key(self):
        ids = tuple((0, int(i), "") if i.isdigit() else (1, 0, i) for i in self.pre)
        return (self.core, 1 if not self.pre else 0, ids)

    def __eq__(self, other):
        return isinstance(other, Version) and self._key() == other._key()

    def __hash__(self):
        return hash(self._key())

    def __lt__(self, other):
        return self._key() < other._key()

    def __le__(self, other):
        return self._key() <= other._key()

    def __gt__(self, other):
        return self._key() > other._key()

    def __ge__(self, other):
        return self._key() >= other._key()

    def __repr__(self):
        return f"Version({self.text!r})"
