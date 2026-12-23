"""Version constraints.

A constraint is one or more clauses separated by commas (all must hold);
whitespace around clauses and between an operator and its version is ignored.
Clause forms (versions must be full MAJOR.MINOR.PATCH[-pre]):
  >=V  >V  <=V  <V  =V  ==V  !=V    comparison by precedence ("=" == "==")
  V                                  same as =V
  ^V   >=V and below the next "breaking" version: ^1.2.3 -> <2.0.0,
       ^0.2.3 -> <0.3.0, ^0.0.3 -> <0.0.4
  ~V   >=V and <MAJOR.(MINOR+1).0
  *    any version (but see prerelease rule)
Prerelease rule: a version that has a prerelease part satisfies a constraint
only if some clause of that constraint names a prerelease of the same
MAJOR.MINOR.PATCH (e.g. ">=1.0.0-alpha" accepts 1.0.0-beta.2 but not
1.1.0-alpha; "^1.2.3" and "*" accept no prereleases at all).
Empty or malformed constraints raise ValueError.
"""
import re

from version import Version

_RE = re.compile(r"^(<=|>=|==|!=|<|>|=|\^|~)?\s*(\S+)$")


class Constraint:
    def __init__(self, text: str):
        self.text = text
        self.clauses = []          # (op, Version) with op in >= > <= < == !=
        if not text.strip():
            raise ValueError("empty constraint")
        for part in text.split(","):
            self._add(part.strip())

    def _add(self, part):
        if part == "*":
            return
        m = _RE.match(part)
        if not m:
            raise ValueError(f"bad clause {part!r}")
        op, vtext = m.groups()
        v = Version(vtext)
        if op in (None, "=", "=="):
            self.clauses.append(("==", v))
        elif op == "^":
            self.clauses.append((">=", v))
            if v.major > 0:
                upper = f"{v.major + 1}.0.0"
            elif v.minor > 0:
                upper = f"0.{v.minor + 1}.0"
            else:
                upper = f"0.0.{v.patch + 1}"
            self.clauses.append(("<", Version(upper)))
        elif op == "~":
            self.clauses.append((">=", v))
            self.clauses.append(("<", Version(f"{v.major}.{v.minor + 1}.0")))
        else:
            self.clauses.append((op, v))

    def matches(self, v: Version) -> bool:
        if v.pre and not any(b.pre and b.core == v.core for _op, b in self.clauses):
            return False
        for op, bound in self.clauses:
            ok = {
                ">=": v >= bound, ">": v > bound, "<=": v <= bound,
                "<": v < bound, "==": v == bound, "!=": v != bound,
            }[op]
            if not ok:
                return False
        return True
