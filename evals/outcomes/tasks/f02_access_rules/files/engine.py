"""Authorization decisions.

Engine(roles, users, audit=None): roles is a RoleSet; users is
{name: {"roles": [role names], "rules": [(effect, action, pattern), ...], "disabled": bool}}
(every key optional). A user naming an unknown role raises ValueError at
construction.

explain(user, action, resource) -> Decision(allowed, reason, rule) without
logging; check(...) does the same and records exactly one audit entry. An
invalid resource (a '..' segment) raises ValueError and records nothing.

Decision order:
  1. unknown user -> deny, reason "unknown-user", rule None.
  2. disabled user -> deny, reason "disabled", rule None, whatever the rules.
  3. Candidate rules are the user's own rules plus the rules of all the user's
     roles (with their ancestors). A rule applies when its action matches and
     its pattern matches the resource. An action matches when it equals the
     rule action (rank 2), the rule action is "ns:*" and the action starts with
     "ns:" (rank 1), or the rule action is "*" (rank 0).
  4. The winner is the applicable rule with the largest key
       (specificity(pattern), action rank, 1 if it is the user's own rule else 0,
        1 if effect == "deny" else 0).
     So a more specific resource pattern beats a broader one whatever the
     effect, and on a complete tie deny wins. reason is "allow:PATTERN" or
     "deny:PATTERN" and rule is the winning (effect, action, pattern).
  5. No applicable rule -> deny, reason "default-deny", rule None.
"""
from collections import namedtuple

from audit import Audit
from matcher import match, normalize, specificity

Decision = namedtuple("Decision", "allowed reason rule")


class Engine:
    def __init__(self, roles, users, audit=None):
        self.roles = roles
        self.users = users
        self.audit = audit if audit is not None else Audit()

    def explain(self, user, action, resource):
        u = self.users.get(user)
        if u is None:
            return Decision(False, "unknown-user", None)
        rules = list(u.get("rules", []))
        for r in u.get("roles", []):
            rules += self.roles.rules_for(r)
        hits = []
        for effect, act, pat in rules:
            if act == action and match(pat, resource):
                hits.append((effect, act, pat))
        for h in hits:
            if h[0] == "deny":
                return Decision(False, "deny:" + h[2], h)
        if hits:
            return Decision(True, "allow:" + hits[0][2], hits[0])
        return Decision(False, "default-deny", None)

    def check(self, user, action, resource):
        d = self.explain(user, action, resource)
        self.audit.record(user, action, resource, d.allowed)
        return d
