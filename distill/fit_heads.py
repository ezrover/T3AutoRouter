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


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-z))


def softmax(logits, axis=-1):
    z = np.asarray(logits, float)
    z = z - z.max(axis=axis, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=axis, keepdims=True)


def log_loss(probs, targets, eps=1e-12):
    """Cross-entropy in nats. Supports binary (1D) and multiclass (2D probs with int or soft targets)."""
    p = np.clip(np.asarray(probs, float), eps, 1.0 - eps)
    t = np.asarray(targets, float)
    if p.ndim == 1:
        return float(-(t * np.log(p) + (1.0 - t) * np.log(1.0 - p)).mean())
    if t.ndim == 1:
        t = np.eye(p.shape[1])[t.astype(int)]
    return float(-(t * np.log(p)).sum(axis=1).mean())


def brier_score(probs, targets):
    """Mean squared probability error (binary 1D or multiclass 2D)."""
    p = np.asarray(probs, float)
    t = np.asarray(targets, float)
    if p.ndim == 2 and t.ndim == 1:
        t = np.eye(p.shape[1])[t.astype(int)]
    if p.ndim == 2:
        return float(((p - t) ** 2).sum(axis=1).mean())
    return float(((p - t) ** 2).mean())


def ece(probs, targets, bins=10):
    """Expected Calibration Error with equal-count bins.

    For multiclass soft targets (2D), computes target-relative ECE (SWE-Decision definition):
    weighted average of |mean predicted confidence - mean target probability of the predicted option|.
    """
    p = np.asarray(probs, float)
    t = np.asarray(targets, float)
    if p.ndim == 1:
        conf, acc = p, t
    else:
        pred = p.argmax(axis=1)
        idx = np.arange(len(p))
        conf = p[idx, pred]
        acc = t[idx, pred] if t.ndim == 2 else (pred == t.astype(int)).astype(float)
    n = len(conf)
    if n == 0:
        return float("nan")
    order = np.argsort(conf)
    conf, acc = conf[order], acc[order]
    edges = np.linspace(0, n, min(bins, n) + 1, dtype=int)
    err = 0.0
    for k in range(len(edges) - 1):
        lo, hi = edges[k], edges[k + 1]
        if hi > lo:
            err += (hi - lo) / n * abs(float(conf[lo:hi].mean()) - float(acc[lo:hi].mean()))
    return float(err)


def calibrate_temperature(logits, targets, is_binary=False):
    """Fit a positive scalar logit scale (1 / temperature) minimizing Soft CE / BCE on held-out logits.

    For binary logits where the intercept should also be adjusted (Platt scaling), use `calibrate_binary`.
    """
    z = np.asarray(logits, float)
    t = np.asarray(targets, float)

    def loss(scale):
        p = sigmoid(scale * z) if is_binary else softmax(scale * z)
        return log_loss(p, t)

    grid = np.geomspace(0.05, 50.0, 41)
    best_i = int(np.argmin([loss(s) for s in grid]))
    lo = grid[max(0, best_i - 1)]
    hi = grid[min(len(grid) - 1, best_i + 1)]
    phi = (5.0 ** 0.5 - 1.0) / 2.0
    for _ in range(25):
        m1 = hi - phi * (hi - lo)
        m2 = lo + phi * (hi - lo)
        if loss(m1) < loss(m2):
            hi = m2
        else:
            lo = m1
    return float(0.5 * (lo + hi))


def calibrate_binary(logits, targets, steps=200, lr=0.2):
    """Platt scaling: fit (scale >= 0, shift) minimizing BCE on out-of-fold binary logits."""
    z = np.asarray(logits, float)
    t = np.asarray(targets, float)
    prior = float(np.clip(t.mean(), 1e-4, 1.0 - 1e-4))
    a, b = 1.0, float(np.log(prior / (1.0 - prior))) - float(z.mean())
    n = max(len(z), 1)
    for _ in range(steps):
        p = sigmoid(a * z + b)
        diff = (p - t) / n
        a = max(0.0, a - lr * float(diff @ z))
        b -= lr * float(diff.sum())
    return float(a), float(b)


def soft_ce_fit(X, Y_soft, lam=1.0, steps=400, lr=0.5):
    """Fit a linear multiclass head minimizing Soft Cross-Entropy on probabilistic targets Y_soft."""
    X = np.asarray(X, float)
    Y = np.asarray(Y_soft, float)
    if Y.ndim == 1:
        classes = int(Y.max()) + 1
        Y = np.eye(classes)[Y.astype(int)]
    mean = X.mean(0)
    C = X - mean
    W = np.zeros((X.shape[1], Y.shape[1]))
    b = np.zeros(Y.shape[1])
    n = len(X)
    for _ in range(steps):
        p = softmax(C @ W + b)
        diff = (p - Y) / n
        W -= lr * (C.T @ diff + lam * W / n)
        b -= lr * diff.sum(axis=0)
    return mean, W, b


def soft_ce_predict_proba(model, X, scale=1.0):
    mean, W, b = model
    return softmax(((np.asarray(X, float) - mean) @ W + b) * scale)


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


def pass_prob_task(rows, X, folds=5, shuffles=200, seed=0, with_length=True):
    """Fit per-model calibrated pass-probability heads P(pass | prompt, model) on grouped folds.

    Uses inner grouped-fold logits to fit a scalar temperature (logit scale) per model with zero leakage
    into the outer test fold. Reports ECE, Brier, cross-entropy (bits), and AUC against uncalibrated
    logistic, prior, length-only, and shuffled-label controls.
    """
    keep = [i for i, r in enumerate(rows) if isinstance(r.get("passes"), dict) and r["passes"]]
    if len(keep) < 10:
        return {"n": len(keep), "skipped": "need at least 10 rows with per-model passes"}
    rows = [rows[i] for i in keep]
    X_base = np.asarray(X[keep], float)
    length = np.log1p(np.array([len(r["prompt"]) for r in rows], float))
    models = sorted(rows[0]["passes"])
    ln2 = float(np.log(2.0))
    per_model = {}
    rng = np.random.default_rng(seed)

    def fold_features(train_idx, test_idx):
        if not with_length:
            return X_base[train_idx], X_base[test_idx]
        lmean = float(length[train_idx].mean())
        lstd = float(length[train_idx].std() or 1.0)
        x_tr = np.column_stack((X_base[train_idx], (length[train_idx] - lmean) / lstd))
        x_te = np.column_stack((X_base[test_idx], (length[test_idx] - lmean) / lstd))
        return x_tr, x_te

    for m in models:
        y = np.array([float(bool(r["passes"][m])) for r in rows])
        if y.sum() in (0, len(y)) or min(y.sum(), len(y) - y.sum()) < 3:
            per_model[m] = {"skipped": f"nearly constant ({int(y.sum())}/{len(y)})"}
            continue

        def eval_labels(labels, calibrate=True):
            raw_p = np.full(len(labels), np.nan)
            cal_p = np.full(len(labels), np.nan)
            pri_p = np.full(len(labels), np.nan)
            len_p = np.full(len(labels), np.nan)
            scales = []
            for train, test in grouped_folds(rows, folds):
                x_tr, x_te = fold_features(train, test)
                w, b = logistic_fit(x_tr, labels[train])
                z_test = x_te @ w + b
                raw_p[test] = sigmoid(z_test)
                pri_p[test] = float(labels[train].mean())
                lx_tr = length[train, None]
                lx_te = length[test, None]
                lmean, lstd = float(lx_tr.mean()), float(lx_tr.std() or 1.0)
                lw, lb = logistic_fit((lx_tr - lmean) / lstd, labels[train])
                len_p[test] = sigmoid(((lx_te - lmean) / lstd) @ lw + lb)
                if calibrate:
                    # Inner grouped CV on train to get out-of-fold logits for Platt fitting.
                    oof = np.full(len(train), np.nan)
                    train_rows = [rows[i] for i in train]
                    inner_folds = sorted({r["fold"] for r in train_rows})
                    for f in inner_folds:
                        iv = np.array([j for j, r in enumerate(train_rows) if r["fold"] == f])
                        it = np.array([j for j, r in enumerate(train_rows) if r["fold"] != f])
                        if len(iv) and len(it):
                            xi_tr, xi_va = fold_features(train[it], train[iv])
                            wi, bi = logistic_fit(xi_tr, labels[train[it]])
                            oof[iv] = xi_va @ wi + bi
                    ok_i = ~np.isnan(oof)
                    scale, shift = calibrate_binary(oof[ok_i], labels[train[ok_i]]) if ok_i.any() else (1.0, 0.0)
                    scales.append(scale)
                    cal_p[test] = sigmoid(scale * z_test + shift)
                else:
                    cal_p[test] = raw_p[test]
            ok = ~np.isnan(cal_p)
            return raw_p[ok], cal_p[ok], pri_p[ok], len_p[ok], labels[ok], scales

        raw_p, cal_p, pri_p, len_p, yt, scales = eval_labels(y, calibrate=True)
        # Score shuffled models against their own permuted labels (matching cheap_ok_task).
        shuf_aucs = []
        for _ in range(shuffles):
            perm = rng.permutation(y)
            sp, _, _, _, sp_y, _ = eval_labels(perm, calibrate=False)
            shuf_aucs.append(auc(sp, sp_y > 0))
        shuf_aucs.sort()
        shuf_p95 = shuf_aucs[int(0.95 * len(shuf_aucs)) - 1]
        raw_auc = auc(raw_p, yt > 0)
        cal_auc = auc(cal_p, yt > 0)
        length_auc = auc(len_p, yt > 0)
        uni_p = np.full(len(yt), 0.5)
        clears = (cal_auc > max(length_auc + 0.05, shuf_p95)) and (log_loss(cal_p, yt) < min(log_loss(pri_p, yt), log_loss(uni_p, yt)))
        per_model[m] = {
            "n": len(yt),
            "pass_rate": round(float(yt.mean()), 4),
            "calibrated": {
                "ce_bits": round(log_loss(cal_p, yt) / ln2, 4),
                "ece": round(ece(cal_p, yt), 4),
                "brier": round(brier_score(cal_p, yt), 4),
                "auc": round(cal_auc, 4),
                "mean_scale": round(float(np.mean(scales)), 4) if scales else 1.0,
            },
            "uncalibrated": {
                "ce_bits": round(log_loss(raw_p, yt) / ln2, 4),
                "ece": round(ece(raw_p, yt), 4),
                "brier": round(brier_score(raw_p, yt), 4),
                "auc": round(raw_auc, 4),
            },
            "controls": {
                "uniform_ce_bits": round(log_loss(uni_p, yt) / ln2, 4),
                "prior_ce_bits": round(log_loss(pri_p, yt) / ln2, 4),
                "prior_brier": round(brier_score(pri_p, yt), 4),
                "length_ce_bits": round(log_loss(len_p, yt) / ln2, 4),
                "length_auc": round(length_auc, 4),
                "shuffled_auc_95th": round(shuf_p95, 4),
            },
            "beats_prior_ce": bool(log_loss(cal_p, yt) < log_loss(pri_p, yt)),
            "beats_uncalibrated_ce": bool(log_loss(cal_p, yt) <= log_loss(raw_p, yt)),
            "beats_all_controls": bool(clears),
        }
    return {"n": len(rows), "models": per_model}


def embed_all(prompts, cache_dir):
    """Embed through the router's own server, caching by model tag and prompt hash."""
    sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
    import engine, t3route
    engine.ensure_server()
    tag = engine.model_tag()
    cache = Path(cache_dir) / f"vectors-{tag}.json"
    store = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    cache.parent.mkdir(parents=True, exist_ok=True)
    added = 0
    clipped_prompts = [p[:4000] + p[-2000:] if len(p) > 6000 else p for p in prompts]
    for clipped in clipped_prompts:
        key = hashlib.sha256(("v2:" + clipped).encode()).hexdigest()
        if key not in store:
            store[key] = t3route.embed(clipped)
            added += 1
            if added % 20 == 0:
                cache.write_text(json.dumps(store), encoding="utf-8")
    if added:
        cache.write_text(json.dumps(store), encoding="utf-8")
    return np.array([store[hashlib.sha256(("v2:" + c).encode()).hexdigest()] for c in clipped_prompts]), tag


def from_file(path, n_pool):
    """Scored embeddings made elsewhere (for example by wsp.py on a GPU): an .npz with arrays `pool` and `sealed`."""
    z = np.load(path)
    return lambda prompts: (np.concatenate([z["pool"], z["sealed"]]), "file:" + Path(path).name)


def fit_calibrated_pass_heads(rows, X, folds=5, lam=1.0, steps=400, lr=0.5):
    """Fit full-data per-model logistic heads + OOF-calibrated logit scales on (X, standardized log1p(len))."""
    length = np.log1p(np.array([len(r["prompt"]) for r in rows], float))
    lmean, lstd = float(length.mean()), float(length.std() or 1.0)
    X_use = np.column_stack((np.asarray(X, float), (length - lmean) / lstd))
    models = sorted(rows[0]["passes"])
    weights, biases, scales, shifts = [], [], [], []
    for m in models:
        y = np.array([float(bool(r["passes"][m])) for r in rows])
        oof = np.full(len(y), np.nan)
        for train, test in grouped_folds(rows, folds):
            wt, bt = logistic_fit(X_use[train], y[train], lam=lam, steps=steps, lr=lr)
            oof[test] = X_use[test] @ wt + bt
        ok = ~np.isnan(oof)
        scale, shift = calibrate_binary(oof[ok], y[ok]) if ok.any() else (1.0, 0.0)
        w, b = logistic_fit(X_use, y, lam=lam, steps=steps, lr=lr)
        weights.append(w.tolist())
        biases.append(float(b))
        scales.append(float(scale))
        shifts.append(float(shift))
    return {"models": models, "weights": weights, "bias": biases, "scale": scales, "shift": shifts,
            "length_mean": lmean, "length_std": lstd}


def run(data_dir, embed, folds=5, shuffles=200):
    data = Path(data_dir)
    pool = [json.loads(l) for l in (data / "dataset.jsonl").read_text(encoding="utf-8").splitlines()]
    sealed_path = data / "sealed.jsonl"
    sealed = [json.loads(l) for l in sealed_path.read_text(encoding="utf-8").splitlines()] if sealed_path.exists() else []
    X, tag = embed([r["prompt"] for r in pool] + [r["prompt"] for r in sealed])
    Xp, Xs = X[:len(pool)], X[len(pool):]
    report = {"model": tag, "pool": len(pool), "sealed": len(sealed)}
    if pool and "tier" in pool[0]:
        report["tier"] = tier_task(pool, Xp, folds)
        report["cheap_ok"] = cheap_ok_task(pool, Xp, folds, shuffles)
        if sealed:
            y = np.array([TIERS.index(r["tier"]) for r in pool])
            ys = np.array([TIERS.index(r["tier"]) for r in sealed])
            pred = ridge_predict(ridge_fit(Xp, y, len(TIERS)), Xs)
            report["tier"]["sealed_exact"] = float((pred == ys).mean())
            report["tier"]["sealed_within_one"] = float((abs(pred - ys) <= 1).mean())
            report["tier"]["sealed_majority_exact"] = float((ys == np.bincount(y, minlength=4).argmax()).mean())
    if any(isinstance(r.get("passes"), dict) and r["passes"] for r in pool):
        report["pass_prob"] = pass_prob_task(pool, Xp, folds, shuffles)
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
