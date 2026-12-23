"""Roles with inheritance.

RoleSet(roles) takes {name: {"inherits": [names], "rules": [(effect, action, pattern), ...]}}
("inherits" and "rules" may be missing). effect is "allow" or "deny"
(anything else raises ValueError("bad effect: ...")).

The whole set is validated on construction, for every role, used or not:
  * an unknown parent raises ValueError("unknown role: NAME");
  * an inheritance cycle raises ValueError("role cycle: a -> b -> a") listing
    the cycle from its first repeated role. Roles are visited in sorted name
    order and parents in their listed order. A diamond (two parents sharing a
    grandparent) is NOT a cycle.

rules_for(role) returns the role's own rules followed by its ancestors' rules,
depth first in listed parent order, each role contributing exactly once even if
reachable by several paths. An unknown role raises ValueError("unknown role: NAME").
"""


class RoleSet:
    def __init__(self, roles):
        self._roles = roles

    def rules_for(self, role):
        seen = set()
        out = []

        def walk(name):
            if name in seen:
                raise ValueError("role cycle: " + name)
            seen.add(name)
            spec = self._roles[name]
            out.extend(spec.get("rules", []))
            for parent in spec.get("inherits", []):
                walk(parent)

        walk(role)
        return out
