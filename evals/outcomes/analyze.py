#!/usr/bin/env python3
"""Print pass rate and mean time per setting and tier from results.jsonl, without the excluded tasks."""
import collections, json, os
here = os.path.dirname(os.path.abspath(__file__))
EXCLUDED = set(json.load(open(here + "/excluded.json")))  # prompts that contradict or under-specify their tests
tier = {}
for name in os.listdir(here + "/tasks"):
    if name.startswith("manifest_"):
        tier.update(json.load(open(f"{here}/tasks/{name}")))
cells = {}
for line in open(here + "/results.jsonl"):
    r = json.loads(line)
    if not r.get("infra") and r["task"] in tier and r["task"] not in EXCLUDED:
        cells[(r["task"], r["config"])] = r
tiers = ["trivial", "standard", "hard", "extreme"]
print(f"{'setting':14s}", *[f"{t:>9}" for t in tiers], "      all  mean s")
for c in sorted({c for _, c in cells}):
    cols, rows = [], [r for (t, k), r in cells.items() if k == c]
    for t in tiers:
        v = [r["pass"] for r in rows if tier[r["task"]] == t]
        cols.append(f"{sum(v)}/{len(v)}")
    print(f"{c:14s}", *[f"{x:>9}" for x in cols], f"{sum(r['pass'] for r in rows)}/{len(rows)}".rjust(9), f"{sum(r['sec'] for r in rows)/len(rows):7.0f}")
fails = collections.Counter(t for (t, _), r in cells.items() if not r["pass"])
print("\nTasks any setting failed:", dict(sorted(fails.items())))
