"""Select a solver directly from measured pass vectors on unseen repositories."""
import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path

import numpy as np
from model_loop import search
from qwen_edit import Arena, DictAdapter, apply_diff, digest, edit, grouped_folds, replay


TRAITS = {
    "debugging": r"\b(?:bug|regression|fails?|broken|incorrect|unexpected|traceback|exception)\b",
    "feature": r"\b(?:implement|introduce|support|feature|add|extend)\b",
    "testing": r"\b(?:tests?|pytest|assert|fixture|coverage)\b",
    "persistence": r"\b(?:sql|database|migration|query|schema|transaction|orm|queryset)\w*\b",
    "api": r"\b(?:api|request|response|http|endpoint|client|server)\b",
    "concurrency": r"\b(?:async|thread|concurrency|parallel|lock|race|mutex|deadlock)\w*\b",
    "numeric": r"\b(?:array|tensor|matrix|dtype|numpy|precision|float)\w*\b",
    "compatibility": r"\b(?:deprecated|backwards?|compatibility|version|upgrade)\b",
    "code_sample": r"~~~|>>>|(?:^|\n)\s*(?:def |class |import |from \w+ import )|\x60{3}",
    "constraints": r"\b(?:must|without|avoid|required|preserve|only)\b",
}


def traits(prompt):
    return [int(bool(re.search(pattern, prompt, re.I))) for pattern in TRAITS.values()]


def strengths(features, targets, test):
    # Shrink sparse trait effects toward zero. Each column predicts one solver's
    # advantage relative to the other solvers on the same tasks.
    mean = features.mean(0)
    z = features - mean
    effects = np.linalg.solve(z.T @ z + 10*np.eye(z.shape[1]), z.T @ (targets-targets.mean(0)))
    return targets - z @ effects, (test-mean) @ effects, effects


def choose(x, y, test, lengths=None, adjustment=0):
    if lengths is not None:
        x = np.column_stack((x, lengths[0]))
        test = np.column_stack((test, lengths[1]))
    # Estimate relative pass rates, retaining the training prior for unfamiliar inputs.
    z = x - x.mean(0)
    weights = np.linalg.solve(z @ z.T + .3*np.eye(len(z)), y - y.mean(0))
    return (y.mean(0) + (test-x.mean(0)) @ z.T @ weights + adjustment).argmax(1)


def evaluate(rows, cache, out, with_length=False, profiles=False):
    names = sorted(rows[0]["passes"])
    y = np.array([[r["passes"][m] for m in names] for r in rows], float)
    y_relative = y - y.mean(1, keepdims=True)
    groups, ids = np.unique([r["group"] for r in rows], return_inverse=True)
    splits = list(grouped_folds(rows, 5))
    if len(splits) != 5 or any(set(ids[a]) & set(ids[b]) for a,b in splits):
        raise ValueError("need five disjoint repository folds")
    key, before = str(cache["name"]), cache["weight"]
    adapter = DictAdapter({key: before.copy()})
    arena = Arena(adapter, 35, out)
    arena.passes = int(cache["passes"])
    base = arena.forward(replay, adapter, key, cache)
    np.testing.assert_allclose(base, cache["vectors"], atol=2e-5)
    length = np.log1p([[len(r["prompt"])] for r in rows])
    features = np.array([traits(r["prompt"]) for r in rows]) if profiles else None
    coefficients = []
    draws = np.random.default_rng(42).integers(len(groups), size=(5000, len(groups)))
    counts = np.bincount(ids)
    reference = None

    def score(method):
        nonlocal reference
        selected = np.full(len(rows), -1)
        for fold, (a,b) in enumerate(splits):
            x, target = base, y_relative[a]
            if method == "majority":
                selected[b] = target.mean(0).argmax()
                continue
            if method == "uniform":
                target = np.zeros_like(target)
            elif method == "shuffled":
                target = np.random.default_rng(fold).permutation(target)
            adjustment = 0
            if profiles and method not in ("length", "embedding_only", "hybrid"):
                target, adjustment, effects = strengths(features[a], target, features[b])
                if method == "original":
                    coefficients.append(effects.tolist())
            if method == "length":
                x = length
            elif method in ("outcomes", "domain", "center"):
                new = edit(before, cache["acts"][a].astype(float),
                           (cache["residual_sum"][a]*cache["norm"]).astype(float),
                           target, cache["norm"], method)
                arena.edit(key, new, method)
                try:
                    path = out / f"{method}-{fold}.npz"
                    arena.save_diff(path)
                    arena.rollback()
                    apply_diff(adapter, path)
                    np.testing.assert_array_equal(adapter.read(key), new)
                    x = arena.forward(replay, adapter, key, cache)
                finally:
                    arena.rollback()
                    np.testing.assert_array_equal(adapter.read(key), before)
            hybrid = with_length and method not in ("length", "embedding_only")
            selected[b] = choose(x[a], target, x[b], (length[a], length[b]) if hybrid else None, adjustment)
        if (selected < 0).any():
            raise ValueError("missing prediction")
        hit = y[np.arange(len(rows)), selected]
        if method == "original":
            reference = hit
        totals = np.bincount(ids, weights=hit)
        delta = np.bincount(ids, weights=hit-reference)
        def interval(values):
            return np.quantile(values[draws].sum(1)/counts[draws].sum(1), [.025,.975]).round(4).tolist()
        result = dict(method=method, solved=int(hit.sum()), macro=float(np.mean(totals/counts)),
                      interval=interval(totals), delta=interval(delta))
        print(result, flush=True)
        result["choices"] = {r["id"]: names[i] for r,i in zip(rows, selected)}
        return result

    history, best = search(score(m) for m in ("original", "outcomes", "domain", "center"))
    controls = [score(m) for m in ("majority", "length", "shuffled", "uniform")]
    if with_length:
        controls.append(score("embedding_only"))
    if profiles:
        controls.append(score("hybrid"))
    return dict(history=history, best=best, controls=controls, passes=arena.passes, with_length=with_length,
                profiles=dict(traits=list(TRAITS), models=names, fold_effects=coefficients) if profiles else None,
                fixed=dict(zip(names, y.sum(0).tolist())), oracle=int(y.max(1).sum()),
                revision=str(cache["revision"]), data_sha256=str(cache["sha"]), base_sha256=digest(before),
                artifacts={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob("*.npz")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--length", action="store_true")
    parser.add_argument("--profiles", action="store_true", help="include length and task-specific solver strengths")
    args = parser.parse_args()
    work = args.work
    data = (work / "data/dataset.jsonl").read_bytes()
    with np.load(work / "qwen_capture.npz") as archive:
        cache = dict(archive)
    if hashlib.sha256(data).hexdigest() != str(cache["sha"]):
        raise ValueError("capture and dataset differ")
    out = Path(tempfile.mkdtemp(prefix="repository-loop-", dir=work))
    report = evaluate([json.loads(line) for line in data.splitlines()], cache, out,
                      args.length or args.profiles, args.profiles)
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(out, report["fixed"], report["best"], report["passes"])
