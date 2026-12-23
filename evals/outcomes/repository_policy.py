#!/usr/bin/env python3
"""Score the router's whole decision path on the 152 real repository tasks (Sonnet 4.6, Opus 4.6 recorded grades).

  python3 evals/outcomes/repositories.py WORK        # once: builds WORK/data/dataset.jsonl (needs network)
  python3 evals/outcomes/repository_policy.py WORK   # needs the local engine (any t3-router call starts it)

The outcome grid holds small, fully specified tasks that every Claude model passes, so it cannot show a
regression on repository work. Run this beside costs.py --shipped before and after any routing change.
A pick of Haiku has no recorded grade here and counts as unsolved, so a nonzero "unmeasured" column is a
warning, not a score. Opus 5.5 and Fable stand in for Opus 4.6, Sonnet 5.5 for Sonnet 4.6.
"""
import collections, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
import engine, t3route

SOLVER = {
    "claude-opus-5-6": "claude-opus-4-6",
    "claude-opus-5-5": "claude-opus-4-6",
    "claude-fable-5-2": "claude-opus-4-6",
    "claude-sonnet-5-6": "claude-sonnet-4-6",
    "claude-sonnet-5-5": "claude-sonnet-4-6",
}


def main(work):
    rows = [json.loads(line) for line in (Path(work) / "data/dataset.jsonl").read_text(encoding="utf-8").splitlines()]
    engine.ensure_server()
    t3route.quota = lambda model: (True, "", None)  # quota state must not change the replay
    small_edit = t3route.small_edit
    print(f"{'policy':34}{'solved':>10}{'unmeasured':>12}  picks")
    for label, policy, rule in (("default head only", "hybrid", False), ("default head + small-edit rule", "hybrid", True),
                                ("four-tier policy", "tiers", False)):
        os.environ["T3_ROUTER_POLICY"] = policy
        t3route.small_edit = small_edit if rule else (lambda prompt: False)
        picks, solved, unmeasured = collections.Counter(), 0, 0
        for row in rows:
            model = t3route._decide(row["prompt"], False, {})["model"]
            picks[model] += 1
            if model in SOLVER:
                solved += row["passes"][SOLVER[model]]
            else:
                unmeasured += 1
        print(f"{label:34}{solved:>6}/{len(rows):<3}{unmeasured:>12}  {dict(picks)}")
    for name in ("claude-opus-4-6", "claude-sonnet-4-6"):
        print(f"{'always ' + name:34}{sum(r['passes'][name] for r in rows):>6}/{len(rows)}")


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
