#!/usr/bin/env python3
"""Cost, overpay and cost-aware choice, from the recorded outcome grid.

  python3 costs.py            print the overpay check and compare policies
  python3 costs.py --write    also write harness/skill/t3-router/costs.json
  python3 costs.py --shipped  also replay the installed router's decisions on the task prompts

Run cost is a proxy: output price x mean seconds, in units of one sonnet-medium run. The grid
stores no token counts, so models that generate faster or slower than their price suggests are
misjudged. Expected cost = run cost + (1 - pass rate) x failure cost, where failure cost is the
follow-on work of noticing a bad result and redoing it (default 5 sonnet-medium runs).
A peer, declared in routes.json, joins a tier only when it has not lost more than `peer_max_net_harm`
tasks net to that tier's own setting on the tasks both ran.
"""
import hashlib, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROUTER = HERE.parents[1] / "harness/skill/t3-router"
sys.path.insert(0, str(HERE))
from grid import CONFIGS  # setting -> (provider, model, options)

ROUTES = json.loads((ROUTER / "routes.json").read_text())
# Follow-on work of a failed run, in sonnet-medium runs: the rerun on a stronger setting (opus-medium measured at
# 2.4) plus someone noticing and checking it. Attention cannot be measured, so the owner sets the total.
FAILURE_COST = float(ROUTES.get("failure_cost_runs", 5.0))
PRICES = json.loads((HERE / "prices.json").read_text())["models"]
SKIP = set(json.loads((HERE / "excluded.json").read_text()))
TIERS = ["trivial", "standard", "hard", "extreme"]
# Settings the grid measured for a router setting it has no row for (5-6 uses 5-5 grid measurements until re-run).
EVIDENCE = {
    "claude-sonnet-5-6|medium": "sonnet-medium",
    "claude-opus-5-6|medium": "opus-medium",
}


def key_of(setting):
    _, model, opts = CONFIGS[setting]
    return f"{model}|{opts[0].split('=')[1]}"


SETTING = {key_of(s): s for s in CONFIGS if not s.startswith("plan")}  # plan mode shares its model with opus-medium
author = {}
for f in HERE.glob("tasks/manifest_*.json"):
    author.update(json.loads(f.read_text()))
ok, secs = {}, {}
for line in (HERE / "results.jsonl").read_text().splitlines():
    r = json.loads(line)
    if not r.get("infra") and r["task"] in author and r["task"] not in SKIP:
        ok[r["task"], r["config"]], secs[r["task"], r["config"]] = r["pass"], r["sec"]
TASKS = sorted({t for t, _ in ok})
SETTINGS = sorted({c for _, c in ok if not c.startswith("plan")})


# Measured dollars per run, from the Claude transcripts (usage_cost.py). Only Claude settings have them.
MEASURED = {}
_usage = HERE / "usage.jsonl"
if _usage.exists():
    _by = {}
    for line in _usage.read_text(encoding="utf-8").splitlines():
        u = json.loads(line)
        if u["usd"] > 0 and not u["label"].startswith("plan"):
            _by.setdefault(u["label"], []).append(u["usd"])
    MEASURED = {k: sum(v) / len(v) for k, v in _by.items() if len(v) >= 40}


def run_cost(setting, task=None):
    model = CONFIGS[setting][1]
    mean = sum(v for (t, c), v in secs.items() if c == setting) / sum(c == setting for _, c in secs)
    return PRICES[model]["out"] * (secs[task, setting] if task else mean)


BASE = run_cost("sonnet-medium")


def unit(s, t=None):
    """Run cost in sonnet-medium runs: measured dollars when this setting has them, else price x seconds."""
    if s in MEASURED and "sonnet-medium" in MEASURED:
        return MEASURED[s] / MEASURED["sonnet-medium"]
    return run_cost(s, t) / BASE
passes = {s: sum(ok[t, s] for t in TASKS if (t, s) in ok) for s in SETTINGS}
count = {s: sum((t, s) in ok for t in TASKS) for s in SETTINGS}
def observed_failure_rates(path, min_n=30):
    """Failure rate per `model|effort` from the router's own log: a launch row, then `--outcome` rows for its thread.
    `fail` and `rework` both count as failures. A setting needs `min_n` tagged threads before its rate is used."""
    launches, outcomes = {}, {}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if "model" in row and "thread" in row:
            launches[row["thread"]] = f"{row['model']}|{row.get('effort')}"
        elif "outcome" in row:
            outcomes[row["thread"]] = row["outcome"]  # the last tag for a thread wins
    per = {}
    for thread, outcome in outcomes.items():
        if thread in launches:
            per.setdefault(launches[thread], []).append(outcome != "pass")
    return {k: sum(v) / len(v) for k, v in per.items() if len(v) >= min_n}


import os
OBSERVED = observed_failure_rates(Path(os.environ.get("T3_ROUTER_CACHE", Path.home() / ".cache/t3-router")) / "usage.jsonl")


def failure_rate(s):
    return OBSERVED.get(key_of(s), 1 - passes[s] / count[s])


expected = lambda s: unit(s) + failure_rate(s) * FAILURE_COST


def net_harm(peer, ref):
    both = [t for t in TASKS if (t, peer) in ok and (t, ref) in ok]
    return sum(ok[t, ref] and not ok[t, peer] for t in both) - sum(ok[t, peer] and not ok[t, ref] for t in both)


def evidence_of(model, effort):
    return EVIDENCE.get(f"{model}|{effort}") or SETTING.get(f"{model}|{effort}")


def tier_setting(tier):
    model, effort = ROUTES["tiers"][tier]
    return evidence_of(model, effort)


def candidate_entries(tier):
    """The tier's own (model, effort, evidence, net_lost), then admitted peers, cheapest expected cost first."""
    own_model, own_effort = ROUTES["tiers"][tier]
    own = evidence_of(own_model, own_effort)
    out = [(own_model, own_effort, own, 0)]
    for model, effort in ROUTES.get("peers", {}).get(tier, []):
        s = evidence_of(model, effort)
        harm = net_harm(s, own) if s else None
        if s and harm <= ROUTES.get("peer_max_net_harm", 1):
            out.append((model, effort, s, harm))
    return sorted(out, key=lambda x: expected(x[2]))


def candidates(tier):
    """The tier's own setting, then admitted peers, cheapest expected cost first."""
    return [(s, harm) for _, _, s, harm in candidate_entries(tier)]


def risky(task):
    text = (HERE / "tasks" / task / "prompt.md").read_text()
    return bool(re.search(ROUTES["risk"], text, re.I))


def policy(name):
    pick = {}
    for t in TASKS:
        tier = author[t]
        pick[t] = candidates(tier)[0][0] if name == "cost-aware" else tier_setting(tier)
        if name == "always-sonnet": pick[t] = "sonnet-medium"
        if name == "always-haiku": pick[t] = "haiku-low"
    return pick


def shipped():
    """What the installed router picks for each task prompt: its whole decision path, quota state pinned."""
    sys.path.insert(0, str(ROUTER))
    import t3route
    t3route.quota = lambda model: (True, "", None)
    pick = {}
    for t in TASKS:
        d = t3route._decide((HERE / "tasks" / t / "prompt.md").read_text(encoding="utf-8").strip(), False, {})
        pick[t] = evidence_of(d["model"], d["effort"])
    return pick


def score(pick):
    done = [(t, s) for t, s in pick.items() if (t, s) in ok]
    return len(done), sum(ok[x] for x in done), sum(unit(s, t) for t, s in done)


def main():
    if OBSERVED:
        print("observed failure rates from the router log:", {k: round(v, 3) for k, v in OBSERVED.items()})
    print(f"1.00 = one sonnet-medium run; measured dollars for {', '.join(sorted(MEASURED)) or 'none'}, "
          f"price x seconds for the rest; failure cost {FAILURE_COST:g} runs\n")
    print(f"{'setting':14}{'pass':>8}{'run':>8}{'expected':>10}")
    for s in sorted(SETTINGS, key=expected):
        print(f"{s:14}{passes[s]:>5}/{count[s]:<3}{unit(s):8.2f}{expected(s):10.2f}")
    print("\nOverpay: per task, the author-tier setting against the cheapest setting that passed it")
    cheap = {t: min((s for s in SETTINGS if ok.get((t, s))), key=lambda s: unit(s, t)) for t in TASKS if any(ok.get((t, s)) for s in SETTINGS)}
    for tier in TIERS:
        own, ts = tier_setting(tier), [t for t in TASKS if author[t] == tier]
        ts = [t for t in ts if (t, own) in ok and t in cheap]
        extra = sum(unit(own, t) - unit(cheap[t], t) for t in ts)
        paid = sum(unit(own, t) for t in ts)
        sonnet_ok = sum(ok.get((t, "sonnet-medium"), False) for t in ts)
        print(f"  {tier:9} {own:13} {len(ts):2} tasks, cost {paid:6.1f}, above cheapest passing {extra:6.1f} ({extra/paid:.0%}); sonnet-medium passes {sonnet_ok}/{len(ts)}")
    flagged = [t for t in TASKS if risky(t)]
    print(f"  risk-word prompts in the grid: {len(flagged)} of {len(TASKS)}" + (f" ({', '.join(flagged)})" if flagged else ""))
    print("\nPolicies on the recorded grid (author tiers stand in for a perfect classifier)")
    for name in ("tier-map", "cost-aware", "always-sonnet", "always-haiku"):
        n, p, c = score(policy(name))
        print(f"  {name:14} pass {p}/{n}  cost {c:6.1f}  per task {c/n:5.2f}")
    if "--shipped" in sys.argv:
        pick = shipped()
        n, p, c = score(pick)
        print(f"  {'shipped-router':14} pass {p}/{n}  cost {c:6.1f}  per task {c/n:5.2f}  (policy {os.environ.get('T3_ROUTER_POLICY', 'hybrid')}; "
              f"{len(TASKS) - n} tasks picked an unmeasured setting)")
        print("   picks:", dict(sorted(__import__('collections').Counter(pick.values()).items(), key=str)))
    print("\nCost-aware candidates per tier (setting, net tasks lost to the tier's own setting):")
    for tier in TIERS:
        print(f"  {tier:9}", ", ".join(f"{s} {expected(s):.2f} (lost {h})" for s, h in candidates(tier)))
    if "--write" in sys.argv:
        out = {"source": "evals/outcomes/costs.py", "failure_cost": FAILURE_COST,
               "results_sha256": hashlib.sha256((HERE / "results.jsonl").read_bytes()).hexdigest(),
               "prices_sha256": hashlib.sha256((HERE / "prices.json").read_bytes()).hexdigest(), "tiers": {}}
        for tier in TIERS:
            out["tiers"][tier] = [{"model": model, "effort": effort,
                                   "run": round(unit(s), 3),
                                   "expected": round(expected(s), 3), "pass": f"{passes[s]}/{count[s]}", "net_lost": h,
                                   "evidence": s}
                                  for model, effort, s, h in candidate_entries(tier)]
        (ROUTER / "costs.json").write_text(json.dumps(out, indent=2) + "\n")
        print("\nwrote", ROUTER / "costs.json")


if __name__ == "__main__":
    main()
