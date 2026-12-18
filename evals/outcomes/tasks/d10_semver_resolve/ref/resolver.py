"""Pick versions.

best_match(versions, constraint_text) -> the highest version string (by
precedence) in `versions` satisfying the constraint, or None.

resolve(index, requirements) -> {name: version string}. `requirements` is a
list of (name, constraint_text); a name may appear several times and then ALL
its constraints must hold at once. Unknown package or nothing satisfying ->
NoMatch(name). The result's keys are in order of first appearance.
"""
from constraint import Constraint
from version import Version


class NoMatch(Exception):
    pass


def best_match(versions, constraint_text):
    c = Constraint(constraint_text)
    best = None
    for text in versions:
        v = Version(text)
        if c.matches(v) and (best is None or v > best):
            best = v
    return None if best is None else best.text


def resolve(index, requirements):
    wanted = {}
    for name, ctext in requirements:
        wanted[name] = f"{wanted[name]},{ctext}" if name in wanted else ctext
    out = {}
    for name, ctext in wanted.items():
        found = best_match(index.available(name), ctext)
        if found is None:
            raise NoMatch(name)
        out[name] = found
    return out
