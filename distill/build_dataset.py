#!/usr/bin/env python3
"""Build router training and evaluation data from this repository's own files.

Reads evals/outcomes (what each model and effort passed), harness examples.json (author-labelled prompts)
and evals/holdout.json (sealed). Writes, to --out:
  dataset.jsonl   training pool: one row per prompt, with group, fold, author tier and per-setting outcomes
  sealed.jsonl    the holdout prompts, never to be trained on or tuned against
  manifest.json   SHA-256 of every input and output, counts, class balance and every dropped row

Why it looks like this (each rule exists because the failure happened in an earlier project):
  * rows that share a theme share a group, and folds split by group, so a near-duplicate never straddles train and test
  * any pool prompt that also appears in the sealed set is dropped from the pool, not the sealed set
  * the label "cheapest setting passes" is built from outcomes, not from anyone's opinion of difficulty
"""
import argparse, hashlib, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_SETTINGS = ("haiku-low", "sonnet-medium", "opus-medium", "fable-medium")
THEMES = [  # first keyword found in a task id decides its group; unlisted tasks are their own group
    ("median", "median"), ("chunk", "chunk"), ("interval", "interval"), ("cache", "cache"), ("ttl", "cache"),
    ("invoice", "money"), ("money", "money"), ("coupon", "money"), ("config", "config"), ("expr", "expr"),
    ("calc", "expr"), ("sched", "scheduler"), ("regex", "regex"), ("semver", "semver"), ("slug", "slug"),
    ("duration", "duration"), ("migrat", "migration"), ("retry", "retry"), ("undo", "undo"), ("sql", "sql"),
    ("query", "sql"), ("json", "json"), ("justify", "text"), ("paging", "paging"), ("feed", "paging"),
]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def norm(text):
    return " ".join(text.lower().split())


def group_of(task_id):
    slug = task_id.split("_", 1)[-1].lower()
    for keyword, group in THEMES:
        if keyword in slug:
            return "theme:" + group
    return "task:" + task_id


def fold_of(group, folds):
    return int(hashlib.sha256(group.encode()).hexdigest(), 16) % folds


def load_outcomes(outcomes):
    tiers, excluded = {}, json.loads((outcomes / "excluded.json").read_text(encoding="utf-8"))
    for manifest in sorted((outcomes / "tasks").glob("manifest_*.json")):
        tiers.update(json.loads(manifest.read_text(encoding="utf-8")))
    cells, seconds = {}, {}
    for line in (outcomes / "results.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("infra") or row["task"] not in tiers:
            continue
        cells[(row["task"], row["config"])] = bool(row["pass"])
        seconds.setdefault(row["config"], []).append(row["sec"])
    # Only the settings every task has been graded under: later task batches ran the core four, not all twelve.
    order = [c for c in CORE_SETTINGS if c in seconds]  # cheapest first, by price: seconds ranked Sonnet above Haiku
    return tiers, excluded, cells, order


def build(outcomes=ROOT / "evals/outcomes", examples=ROOT / "harness/skill/t3-router/examples.json",
          holdout=ROOT / "evals/holdout.json", folds=5):
    tiers, excluded, cells, order = load_outcomes(Path(outcomes))
    dropped, rows = [], []
    for task, tier in sorted(tiers.items()):
        if task in excluded:
            dropped.append({"id": task, "why": "excluded: " + excluded[task]})
            continue
        passes = {c: cells[(task, c)] for c in order if (task, c) in cells}
        if len(passes) < len(order):
            dropped.append({"id": task, "why": f"only {len(passes)} of {len(order)} settings graded"})
            continue
        prompt = (Path(outcomes) / "tasks" / task / "prompt.md").read_text(encoding="utf-8").strip()
        cheapest = next((c for c in order if passes[c]), None)
        group = group_of(task)
        rows.append({"id": task, "source": "outcomes", "prompt": prompt, "tier": tier, "group": group,
                     "fold": fold_of(group, folds), "passes": passes, "cheapest_ok": cheapest,
                     "cheap_passes": passes[order[0]]})
    for tier, prompts in json.loads(Path(examples).read_text(encoding="utf-8")).items():
        for prompt in prompts:
            group = "example:" + hashlib.sha256(norm(prompt).encode()).hexdigest()[:10]
            rows.append({"id": group, "source": "examples", "prompt": prompt, "tier": tier, "group": group,
                         "fold": fold_of(group, folds)})
    sealed = [{"id": f"holdout-{i}", "source": "holdout", "prompt": r["prompt"], "tier": r["tier"]}
              for i, r in enumerate(json.loads(Path(holdout).read_text(encoding="utf-8")))]
    sealed_text = {norm(r["prompt"]) for r in sealed}
    kept = []
    for r in rows:
        if norm(r["prompt"]) in sealed_text:
            dropped.append({"id": r["id"], "why": "also in the sealed holdout; removed from the training pool"})
        else:
            kept.append(r)
    seen, pool = set(), []
    for r in kept:
        if norm(r["prompt"]) in seen:
            dropped.append({"id": r["id"], "why": "duplicate prompt inside the pool"})
        else:
            seen.add(norm(r["prompt"]))
            pool.append(r)
    leaks = sealed_text & {norm(r["prompt"]) for r in pool}
    assert not leaks, "sealed prompt reached the pool"
    return pool, sealed, order, dropped


def summarize(pool, sealed, order, dropped, inputs, outputs):
    outcome_rows = [r for r in pool if r["source"] == "outcomes"]
    cheap = sum(r["cheap_passes"] for r in outcome_rows)
    return {
        "inputs": inputs, "outputs": outputs, "settings_cheapest_first": order,
        "pool_rows": len(pool), "sealed_rows": len(sealed), "outcome_rows": len(outcome_rows),
        "tier_counts": {t: sum(r["tier"] == t for r in pool) for t in ("trivial", "standard", "hard", "extreme")},
        "cheapest_setting_passes": {"yes": cheap, "no": len(outcome_rows) - cheap},
        "groups": len({r["group"] for r in pool}), "dropped": dropped,
        "warnings": ([f"the cheapest setting ({order[0]}) passes {cheap} of {len(outcome_rows)} outcome rows; "
                      "with a label this lopsided a trained router has almost nothing to learn from"]
                     if outcome_rows and (cheap / len(outcome_rows) > 0.9 or cheap / len(outcome_rows) < 0.1) else []),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, help="folder for dataset.jsonl, sealed.jsonl, manifest.json")
    parser.add_argument("--folds", type=int, default=5)
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pool, sealed, order, dropped = build(folds=args.folds)
    for name, rows in (("dataset.jsonl", pool), ("sealed.jsonl", sealed)):
        (out / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    inputs = {str(p.relative_to(ROOT)): sha256(p) for p in
              [ROOT / "evals/outcomes/results.jsonl", ROOT / "evals/holdout.json",
               ROOT / "harness/skill/t3-router/examples.json", ROOT / "evals/outcomes/excluded.json"]}
    outputs = {n: sha256(out / n) for n in ("dataset.jsonl", "sealed.jsonl")}
    manifest = summarize(pool, sealed, order, dropped, inputs, outputs)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps({k: manifest[k] for k in ("pool_rows", "sealed_rows", "outcome_rows", "tier_counts",
                                                "cheapest_setting_passes", "groups")}))
    for w in manifest["warnings"]:
        print("WARNING:", w, file=sys.stderr)
    for d in dropped:
        print("dropped", d["id"], "-", d["why"], file=sys.stderr)


if __name__ == "__main__":
    main()
