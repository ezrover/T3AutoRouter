"""Evaluate Qwen edits against paired hidden-test outcomes at medium effort."""
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from qwen_edit import Arena, DictAdapter, TIERS, digest, edit, grouped_folds, replay, ridge_fit, ridge_predict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness/skill/t3-router"))
import t3route


def search(trials):
    history = []
    for trial in trials:
        history.append(trial)
        if len(history) > 1 and trial["solved"] <= history[-2]["solved"]:
            return history, history[-2]["method"]
    return history, history[-1]["method"]


def evaluate(rows, cache, out):
    key, before = str(cache["name"]), cache["weight"]
    adapter = DictAdapter({key: before.copy()})
    arena = Arena(adapter, 35, out)
    arena.passes = int(cache["passes"])
    base = arena.forward(replay, adapter, key, cache)
    np.testing.assert_allclose(base, cache["vectors"], atol=2e-5)
    y = np.array([TIERS.index(r["tier"]) for r in rows])
    aliases = {v: k for k, v in t3route.ROUTES["aliases"].items()}
    models = [t3route.ROUTES["tiers"][t][0] for t in TIERS]
    # Freeze eligibility before comparing trials. Only use fully observed columns.
    measured = [r for r in rows if r.get("passes")]
    eligible = [m for m in models if all(aliases[m]+"-medium" in r["passes"] for r in measured)]
    if not measured or not eligible:
        raise ValueError("no paired medium outcomes")

    def trial(method, control=None):
        solved = correct = 0
        choices = {}
        production = {"old": [], "current": []}
        for fold, (train, test) in enumerate(grouped_folds(rows, 5)):
            x = base
            if method != "original":
                update = edit(before, cache["acts"][train].astype(float),
                              (cache["residual_sum"][train]*cache["norm"]).astype(float),
                              y[train], cache["norm"], method)
                arena.edit(key, update, method)
                try:
                    x = arena.forward(replay, adapter, key, cache)
                    arena.save_diff(out / f"{method}-{fold}.npz")
                finally:
                    arena.rollback()
                    np.testing.assert_array_equal(adapter.read(key), before)
            labels = y[train]
            if control == "length":
                x = np.log1p([[len(r["prompt"])] for r in rows])
            if control == "shuffled":
                labels = np.random.default_rng(42 + fold).permutation(labels)
            pred = ridge_predict(ridge_fit(x[train], labels, 4, .3), x[test])
            if control == "majority":
                pred[:] = np.bincount(labels).argmax()
            if control == "uniform":
                pred[:] = 0  # All centred class targets are zero, argmax breaks ties at zero.
            correct += int((pred == y[test]).sum())
            known = np.array([i for i in train if rows[i].get("passes")], dtype=int)
            for i, tier in zip(test, pred):
                row = rows[i]
                if not row.get("passes"):
                    continue
                with patch.object(t3route, "classify", return_value=(TIERS[tier], [])):
                    route = t3route.decide(row["prompt"], strict=True)
                preferred = aliases[route["model"]]
                old = {"haiku": "low", "fable": "high"}.get(preferred, "medium")
                for name, effort in (("old", old), ("current", route["effort"])):
                    production[name].append(row["passes"].get(preferred+"-"+effort))
                # Rank by nearby failures, then prefer the router's model on ties.
                near = known[np.argsort(np.linalg.norm(x[known] - x[i], axis=1))[:5]]
                pool = [m for m in eligible if models.index(m) >= min(models.index(route["model"]), 2)]
                def rank(m):
                    failures = sum(not rows[j]["passes"][aliases[m]+"-medium"] for j in near)
                    return (0 if control else failures), m != route["model"]
                choice = aliases[min(pool, key=rank)]+"-medium"
                choices[row["id"]] = choice
                solved += int(row["passes"][choice])
        return dict(method=method, solved=solved, total=len(measured), tier_correct=correct,
                    choices=choices, runtime={k: [v.count(True), len(v)-v.count(None)] for k,v in production.items()})

    history, best = search(trial(m) for m in ("original", "domain", "shrink", "domain_center", "center"))
    controls = {name: trial("original", name) for name in ("majority", "length", "shuffled", "uniform")}
    return dict(history=history, best=best, controls=controls, passes=arena.passes, revision=str(cache["revision"]),
                data_sha256=str(cache["sha"]), base_sha256=digest(before),
                artifacts={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob("*.npz")})


if __name__ == "__main__":
    import tempfile
    work = Path(sys.argv[1])
    data = (work / "data/dataset.jsonl").read_bytes()
    with np.load(work / "qwen_capture.npz") as archive:
        cache = dict(archive)
    if hashlib.sha256(data).hexdigest() != str(cache["sha"]):
        raise ValueError("capture and dataset differ")
    out = Path(tempfile.mkdtemp(prefix="model-loop-", dir=work))
    report = evaluate([json.loads(line) for line in data.splitlines()], cache, out)
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(out, report["best"], [{k:v for k,v in t.items() if k != "choices"} for t in report["history"]])
