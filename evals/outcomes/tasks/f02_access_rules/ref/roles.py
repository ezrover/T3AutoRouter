"""Roles with inheritance (see starter docstring)."""


class RoleSet:
    def __init__(self, roles):
        self._roles = roles
        for name, spec in roles.items():
            for eff, _a, _p in spec.get("rules", []):
                if eff not in ("allow", "deny"):
                    raise ValueError(f"bad effect: {eff}")
        done = set()
        for name in sorted(roles):
            self._check(name, [], done)

    def _spec(self, name):
        if name not in self._roles:
            raise ValueError(f"unknown role: {name}")
        return self._roles[name]

    def _check(self, name, stack, done):
        if name in stack:
            cyc = stack[stack.index(name):] + [name]
            raise ValueError("role cycle: " + " -> ".join(cyc))
        if name in done:
            return
        spec = self._spec(name)
        for parent in spec.get("inherits", []):
            self._check(parent, stack + [name], done)
        done.add(name)

    def rules_for(self, role):
        self._spec(role)
        seen = set()
        out = []

        def walk(name):
            if name in seen:
                return
            seen.add(name)
            spec = self._roles[name]
            out.extend(spec.get("rules", []))
            for parent in spec.get("inherits", []):
                walk(parent)

        walk(role)
        return out
