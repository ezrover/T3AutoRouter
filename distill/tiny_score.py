"""Grouped development scores for the tiny encoder screen."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from fit_heads import TIERS, grouped_folds, ridge_fit, ridge_predict, tier_task

MODELS = {
    "sentence-transformers/paraphrase-MiniLM-L3-v2": "4ca70771034acceecb2e72475f72050fcdde4ddc",
    "sentence-transformers/all-MiniLM-L6-v2": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
    "sentence-transformers/all-MiniLM-L12-v2": "a50ef00143b4d5391434df20ae11632588ac25be",
    "BAAI/bge-small-en-v1.5": "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
}
labels = [
    "Simple lookup, typo, short answer, basic explanation or one small edit.",
    "Routine implementation, straightforward bug fix, test or everyday task.",
    "Complex debugging, multiple interacting components, careful analysis or design.",
    "Exceptional difficulty, novel research, mathematical proof or large scale system redesign.",
]


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)


def evaluate(rows, raw):
    labels = np.array([TIERS.index(r["tier"]) for r in rows])
    x = unit(raw.astype(float))
    zero = (x[4:] @ x[:4].T).argmax(1)
    x = x[4:]
    scores = tier_task(rows, x, 5)
    predictions = np.empty_like(labels)
    shuffled = np.empty_like(labels)
    rng = np.random.default_rng(42)
    for train, test in grouped_folds(rows, 5):
        predictions[test] = ridge_predict(ridge_fit(x[train], labels[train], 4), x[test])
        shuffled[test] = ridge_predict(ridge_fit(x[train], rng.permutation(labels[train]), 4), x[test])
    scores.update(zero=float(np.mean(zero == labels)), shuffled=float(np.mean(shuffled == labels)),
                  uniform=float(np.mean(labels == 0)), severe=int(np.sum(labels - predictions >= 2)),
                  zero_counts=np.bincount(zero, minlength=4).tolist(),
                  confusion=np.bincount(4*labels + predictions, minlength=16).reshape(4, 4).tolist())
    return scores


def summarize(rows, pred):
    y = np.array([TIERS.index(r["tier"]) for r in rows])
    pred = np.asarray(pred)
    if pred.shape != y.shape or not np.isin(pred, range(4)).all():
        raise ValueError("invalid tier predictions")
    groups, index = np.unique([r["group"] for r in rows], return_inverse=True)
    samples = np.random.default_rng(42).integers(len(groups), size=(2000, len(groups)))
    hits = np.bincount(index, weights=(pred == y))[samples].sum(1)
    size = np.bincount(index)[samples].sum(1)
    return dict(correct=int(sum(pred == y)), severe=int(sum(y - pred >= 2)),
                interval=np.quantile(hits / size, [.025, .975]).round(3).tolist())


if __name__ == "__main__":
    work = Path(sys.argv[1])
    data = (work / "data/dataset.jsonl").read_bytes()
    rows = [json.loads(line) for line in data.splitlines()]
    with np.load(work / "tiny.npz") as z:
        if str(z["sha"]) != hashlib.sha256(data).hexdigest():
            raise ValueError("dataset differs from the screened prompts")
        for key in z.files:
            if key.endswith("_revision"):
                name = key.removesuffix("_revision")
                print(name, json.dumps(evaluate(rows, z[name])))
                x = unit(z[name].astype(float))
                print("standalone", summarize(rows, (x[4:] @ x[:4].T).argmax(1)))
    for stage in ("direct", "probe", "correct"):
        path = work / (stage + ".npz")
        if not path.exists():
            continue
        with np.load(path) as z:
            if str(z["sha"]) != hashlib.sha256(data).hexdigest():
                raise ValueError("dataset differs from " + stage)
            for key in z.files:
                if key == "sha" or key.endswith(("_revision", "_diff")):
                    continue
                if stage == "direct":
                    print(key, summarize(rows, z[key].argmax(1)))
                else:
                    for method, pred in json.loads(str(z[key]))["results"].items():
                        print(stage, key, method, summarize(rows, pred))
