#!/usr/bin/env python3
"""Fit small heads on frozen embeddings and say whether they beat the baselines that matter.

Rung 0/1 of the plan (docs/router-training.md): no weights change. Two tasks:
  tier      ridge head over the author-labelled tier (what the router ships), scored by grouped cross-validation
            on the pool and once on the sealed holdout
  cheap_ok  logistic head predicting "the cheapest setting passes" from outcomes, scored by grouped AUC

Each score is printed next to the controls that can disagree with it: the majority class, prompt length,
and a label-shuffled run. A head that does not clear all of them has learned nothing.

Needs numpy. Embeddings come from the router's own llama-server (T3_ROUTER_MODEL_FILE picks a custom model)
and are cached by prompt hash and model tag.
"""
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TIERS = ["trivial", "standard", "hard", "extreme"]


def auc(scores, labels):
    """Probability that a random positive outscores a random negative (ties count half)."""
    scores, labels = np.asarray(scores, float), np.asarray(labels, bool)
    pos, neg = scores[labels], scores[~labels]
    if not len(pos) or not len(neg):
        return float("nan")
    diff = pos[:, None] - neg[None, :]
    return float(((diff > 0).sum() + 0.5 * (diff == 0).sum()) / diff.size)


def ridge_fit(X, y, classes, lam=0.3):
    """Same head the router fits at run time: centred features, one-hot targets minus 1/k, kernel ridge."""
    mean = X.mean(0)
    C = X - mean
    T = np.eye(classes)[y] - 1.0 / classes
    alpha = np.linalg.solve(C @ C.T + lam * np.eye(len(C)), T)
    return mean, C.T @ alpha


def ridge_predict(model, X):
    mean, W = model
    return ((X - mean) @ W).argmax(1)


def logistic_fit(X, y, lam=1.0, steps=400, lr=0.5):
    w, b = np.zeros(X.shape[1]), 0.0
    for _ in range(steps):
        p = 1 / (1 + np.exp(-(X @ w + b)))
        w -= lr * ((X.T @ (p - y)) / len(y) + lam * w / len(y))
        b -= lr * float((p - y).mean())
    return w, b


def grouped_folds(rows, folds):
    for k in range(folds):
        test = {i for i, r in enumerate(rows) if r["fold"] % folds == k}
        train = [i for i in range(len(rows)) if i not in test]
        if test and train:
            yield np.array(train), np.array(sorted(test))


def tier_task(rows, X, folds):
    y = np.array([TIERS.index(r["tier"]) for r in rows])
    length = np.array([len(r["prompt"]) for r in rows], float)
    hit = near = base = lhit = n = 0
    margins, correct, low = [], [], []
    for train, test in grouped_folds(rows, folds):
        model = ridge_fit(X[train], y[train], len(TIERS))
        scores = (X[test] - model[0]) @ model[1]
        pred = scores.argmax(1)
        top2 = np.sort(scores, 1)[:, -2:]
        margins += list(top2[:, 1] - top2[:, 0]); correct += list(pred == y[test]); low += list((pred < y[test]) & (y[test] >= 2))
        hit += int((pred == y[test]).sum()); near += int((abs(pred - y[test]) <= 1).sum()); n += len(test)
        base += int((y[test] == np.bincount(y[train], minlength=len(TIERS)).argmax()).sum())
        cuts = np.quantile(length[train], [0.25, 0.5, 0.75])
        order = np.argsort([np.median(length[train][y[train] == t]) if (y[train] == t).any() else 0 for t in range(4)])
        lpred = order[np.searchsorted(cuts, length[test])]
        lhit += int((lpred == y[test]).sum())
    return {"n": n, "ridge_exact": hit / n, "ridge_within_one": near / n,
            "majority_exact": base / n, "length_rule_exact": lhit / n,
            "reliability_by_margin": reliability(margins, correct, low)}


def reliability(margins, correct, low, bins=3):
    """Exact-tier accuracy and under-routed hard/extreme prompts by the gap between the top two scores.

    The ridge scores are not probabilities, so calibration means this: does a larger gap mean a likelier
    correct tier? If not, the gap cannot be used to send uncertain prompts up a tier."""
    m, c, lo = np.array(margins), np.array(correct, float), np.array(low, float)
    edges = np.quantile(m, np.linspace(0, 1, bins + 1))
    out = []
    for k in range(bins):
        pick = (m >= edges[k]) & ((m <= edges[k + 1]) if k == bins - 1 else (m < edges[k + 1]))
        if pick.any():
            out.append({"margin": [round(float(edges[k]), 3), round(float(edges[k + 1]), 3)], "n": int(pick.sum()),
                        "exact": round(float(c[pick].mean()), 3), "hard_or_extreme_sent_low": int(lo[pick].sum())})
    return out


def cheap_ok_task(rows, X, folds, shuffles=200, seed=0):
    keep = [i for i, r in enumerate(rows) if r["source"] == "outcomes"]
    rows, X = [rows[i] for i in keep], X[keep]
    y = np.array([r["cheap_passes"] for r in rows], float)
    positives = int(y.sum())
    if positives in (0, len(y)) or min(positives, len(y) - positives) < 3:
        return {"n": len(y), "skipped": f"label is almost constant ({positives} of {len(y)} positive); "
                                         "nothing to learn. Add tasks the cheapest setting fails."}
    length = np.array([len(r["prompt"]) for r in rows], float)

    def cv(labels):
        score, lscore = np.full(len(y), np.nan), np.full(len(y), np.nan)
        for train, test in grouped_folds(rows, folds):
            w, b = logistic_fit(X[train], labels[train])
            score[test] = X[test] @ w + b
            lscore[test] = length[test]
        ok = ~np.isnan(score)
        return auc(score[ok], labels[ok] > 0), auc(lscore[ok], labels[ok] > 0)
    model_auc, length_auc = cv(y)
    rng = np.random.default_rng(seed)
    shuffled = sorted(cv(rng.permutation(y))[0] for _ in range(shuffles))
    p95 = shuffled[int(0.95 * len(shuffled)) - 1]
    clears = model_auc > max(length_auc + 0.05, p95)
    return {"n": len(y), "positives": positives, "model_auc": model_auc, "length_auc": length_auc,
            "shuffled_label_auc_95th": p95, "beats_all_controls": bool(clears)}


def embed_all(prompts, cache_dir):
    """Embed through the router's own server, caching by model tag and prompt hash."""
    sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
    import t3route
    t3route.ensure_server()
    tag = t3route.model_tag()
    cache = Path(cache_dir) / f"vectors-{tag}.json"
    store = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    for p in prompts:
        key = hashlib.sha256(p.encode()).hexdigest()
        if key not in store:
            store[key] = t3route.embed(p)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(store), encoding="utf-8")
    return np.array([store[hashlib.sha256(p.encode()).hexdigest()] for p in prompts]), tag


def from_file(path, n_pool):
    """Scored embeddings made elsewhere (for example by wsp.py on a GPU): an .npz with arrays `pool` and `sealed`."""
    z = np.load(path)
    return lambda prompts: (np.concatenate([z["pool"], z["sealed"]]), "file:" + Path(path).name)


def run(data_dir, embed, folds=5, shuffles=200):
    data = Path(data_dir)
    pool = [json.loads(l) for l in (data / "dataset.jsonl").read_text(encoding="utf-8").splitlines()]
    sealed = [json.loads(l) for l in (data / "sealed.jsonl").read_text(encoding="utf-8").splitlines()]
    X, tag = embed([r["prompt"] for r in pool] + [r["prompt"] for r in sealed])
    Xp, Xs = X[:len(pool)], X[len(pool):]
    report = {"model": tag, "pool": len(pool), "sealed": len(sealed), "tier": tier_task(pool, Xp, folds),
              "cheap_ok": cheap_ok_task(pool, Xp, folds, shuffles)}
    y = np.array([TIERS.index(r["tier"]) for r in pool])
    ys = np.array([TIERS.index(r["tier"]) for r in sealed])
    pred = ridge_predict(ridge_fit(Xp, y, len(TIERS)), Xs)
    report["tier"]["sealed_exact"] = float((pred == ys).mean())
    report["tier"]["sealed_within_one"] = float((abs(pred - ys) <= 1).mean())
    report["tier"]["sealed_majority_exact"] = float((ys == np.bincount(y, minlength=4).argmax()).mean())
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", required=True, help="folder written by build_dataset.py")
    parser.add_argument("--out", help="write metrics.json here (default: next to the data)")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--embeddings", help="an .npz with arrays pool and sealed, instead of the router's server")
    args = parser.parse_args(argv)
    embed = from_file(args.embeddings, 0) if args.embeddings else (lambda prompts: embed_all(prompts, args.data))
    report = run(args.data, embed, args.folds)
    out = Path(args.out or args.data) / ("metrics-" + Path(args.embeddings).stem + ".json" if args.embeddings else "metrics.json")
    out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
