"""Build planning.

plan(manifest, targets=None, enabled=(), changed=None, jobs=None) -> list[list[str]]
  Returns build batches in order; every package's needs are in earlier batches.
  Validation happens before any graph work, in this order: manifest.load
  (ValueError), `jobs` (None, or an int that is not a bool and >= 1, else
  ValueError), `targets` (every name must be in the manifest, else
  ValueError("unknown package: NAME") for the smallest unknown name), `changed`
  (same check against the whole manifest).
  Then:
    * targets None means every package in the manifest.
    * graph.closure decides what is included (MissingDependency), then
      graph.find_cycle runs on the INCLUDED packages only (CycleError); a cycle
      among packages that are not included is not an error.
    * changed None means build everything included. Otherwise only the included
      packages that are in `changed`, or that transitively need one of them, are
      built; changed names outside the included set are ignored.
    * graph.levels gives the batches of the built set (levels are computed among
      built packages only).
    * jobs splits each level, in name order, into consecutive batches of at most
      `jobs` packages.
"""
from graph import closure, dependents, find_cycle, levels
from manifest import CycleError, load


def plan(manifest, targets=None, enabled=(), changed=None, jobs=None):
    spec = load(manifest)
    if jobs is not None and (type(jobs) is not int or jobs < 1):
        raise ValueError("jobs must be an int >= 1")
    if targets is None:
        targets = sorted(spec)
    targets = list(targets)
    for t in (sorted(set(targets) - set(spec))[:1]):
        raise ValueError(f"unknown package: {t}")
    if changed is not None:
        changed = list(changed)
        for t in (sorted(set(changed) - set(spec))[:1]):
            raise ValueError(f"unknown package: {t}")
    included, edges = closure(spec, targets, set(enabled))
    cyc = find_cycle(edges)
    if cyc:
        raise CycleError(cyc)
    selected = included
    if changed is not None:
        selected = dependents(edges, [c for c in changed if c in included])
    out = levels(edges, selected)
    if jobs:
        out = [lvl[i:i + jobs] for lvl in out for i in range(0, len(lvl), jobs)]
    return out
