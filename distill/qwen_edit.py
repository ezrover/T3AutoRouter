"""Qwen final-layer interventions. Only development rows enter this experiment."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from fit_heads import TIERS, grouped_folds, ridge_fit, ridge_predict, tier_task
from tiny_score import summarize, unit
from wsp import Arena, DictAdapter, apply_diff, digest

METHODS = ("original", "center", "contrast", "ordinal", "shuffle", "uniform")
SELECTIVE = ("original", "domain", "shrink", "domain_center", "random_domain", "uniform")


def edit(weight, acts, residual, y, norm, method):
    """Write a low-rank correction into a subset of final MLP columns."""
    updated = weight.copy()
    # Invert only well-scaled RMSNorm channels. Leave near-zero gains untouched.
    inv = np.divide(1., norm, out=np.zeros_like(norm), where=np.abs(norm) > .5)
    if method in ("domain", "shrink", "domain_center", "random_domain"):
        # Use the strongest direction of variation, without looking at the
        # prompt source, prompt length, or difficulty. Orient toward the long tail.
        z = unit(residual)
        centered = z - z.mean(0)
        axis = np.linalg.svd(centered, full_matrices=False)[2][0]
        score = centered @ axis
        if (score ** 3).mean() < 0:
            axis, score = -axis, -score
        if method == "random_domain":
            score = np.random.default_rng(42).permutation(score)
        gate = (score - np.quantile(score, .25)) / np.ptp(score)
        a = acts - acts.mean(0)
        correlation = np.abs(a.T @ score) / (a.std(0) + 1e-6)
        cols = np.argsort(correlation)[-128:]
        # Project the fold's activation pattern onto the selected neurons.
        basis = acts[:, cols]
        if method == "shrink":
            gate = score
        v = np.linalg.pinv(basis, rcond=.05) @ gate
        scale = np.linalg.norm(residual, axis=1).mean()
        direction = axis * scale if method == "shrink" else residual.mean(0)
        updated[:, cols] -= .65 * np.outer(direction * inv, v)
        if method == "domain_center":
            updated = edit(updated, acts, residual, y, norm, "center")
        return updated
    if method == "center":
        # Estimate the common offset using neurons that fire consistently.
        mean = acts.mean(0)
        cols = np.argsort(abs(mean) / (acts.std(0) + 1e-6))[-64:]
        v = mean[cols] / (mean[cols] @ mean[cols])
        updated[:, cols] -= .65 * np.outer(residual.mean(0) * inv, v)
        return updated
    target = y.astype(float) if method == "outcomes" else np.eye(4)[y]
    if method == "shuffle":
        target = np.random.default_rng(42).permutation(target)
    elif method == "uniform":
        target[:] = .25
    elif method == "ordinal":
        target = target @ np.arange(4)[:, None]
    target -= target.mean(0)
    centered = acts - acts.mean(0)
    spread = centered.std(0) + 1e-6
    response = target.T @ (centered / spread)
    cols = np.argsort(np.linalg.norm(response, axis=0))[-128:]
    directions = response[:, cols] / spread[cols]
    mean = acts[:, cols].mean(0)
    directions -= np.outer(directions @ mean, mean) / (mean @ mean)
    change = (target.T @ unit(residual)).T @ directions
    magnitude = np.linalg.norm(acts[:, cols] @ change.T, axis=1).mean()
    if magnitude:
        scale = .12 * np.linalg.norm(residual, axis=1).mean() / magnitude
        updated[:, cols] += scale * inv[:, None] * change
    return updated


def replay(adapter, key, cache):
    # The final residual connection and RMSNorm scale are followed by unit
    # normalization, which cancels the positive scalar RMS denominator.
    projected = cache["acts"] @ adapter.read(key).T
    residual = cache["residual_sum"] - cache["projected"]
    return unit(((residual + projected) * cache["norm"]).astype(float))


def evaluate(rows, cache, out, methods):
    key = str(cache["name"])
    before = cache["weight"]
    adapter = DictAdapter({key: before.copy()})
    arena = Arena(adapter, 35, out)
    arena.passes = int(cache["passes"])
    baseline = arena.forward(replay, adapter, key, cache)
    np.testing.assert_allclose(baseline, cache["vectors"], atol=2e-5)
    y = np.array([TIERS.index(r["tier"]) for r in rows])
    coding = np.array([r["source"] == "outcomes" for r in rows])
    scores = {"controls": tier_task(rows, baseline, 5)}
    predictions = {}
    for method in methods:
        preds = {lam: np.full(len(y), -1) for lam in (.3, .1)}
        for fold, (train, test) in enumerate(grouped_folds(rows, 5)):
            vectors = baseline
            if method != "original":
                new = edit(before, cache["acts"][train].astype(float),
                           (cache["residual_sum"][train] * cache["norm"]).astype(float),
                           y[train], cache["norm"], method)
                arena.edit(key, new, method)
                try:
                    vectors = arena.forward(replay, adapter, key, cache)
                    if fold == 0 and method in methods[1:4]:
                        path = out / (method + ".npz")
                        arena.save_diff(path)
                        arena.rollback()
                        apply_diff(adapter, path)
                        np.testing.assert_array_equal(arena.forward(replay, adapter, key, cache), vectors)
                finally:
                    arena.rollback()
                    if digest(adapter.read(key)) != digest(before):
                        raise RuntimeError("rollback failed")
            for lam, pred in preds.items():
                pred[test] = ridge_predict(ridge_fit(vectors[train], y[train], 4, lam), vectors[test])
        for lam, pred in preds.items():
            label = method if lam == .3 else method + "_ridge01"
            predictions[label] = pred.tolist()
            scores[label] = dict(summarize(rows, pred), coding=int(np.sum((pred == y) & coding)),
                                 counts=np.bincount(pred, minlength=4).tolist())
            print(label, scores[label])
    if predictions["uniform"] != predictions["original"]:
        raise RuntimeError("uniform intervention changed the baseline")
    report = dict(scores=scores, predictions=predictions, passes=arena.passes,
                  sha=str(cache["sha"]), revision=str(cache["revision"]))
    (out / "report.json").write_text(json.dumps(report, indent=2))


def compare_full(rows, work, cache):
    report = json.loads((work / "qwen_selective/report.json").read_text())
    y = np.array([TIERS.index(row["tier"]) for row in rows])
    with np.load(work / "qwen_verify.npz") as full:
        for field in ("revision", "sha"):
            if str(full[field]) != str(cache[field]) or report[field] != str(cache[field]):
                raise ValueError("inconsistent " + field)
        for method in ("original", "domain"):
            for lam in (.3, .1):
                pred = np.full(len(rows), -1)
                for fold, (train, test) in enumerate(grouped_folds(rows, 5)):
                    x = full["base_vectors" if method == "original" else f"fold{fold}"].astype(float)
                    pred[test] = ridge_predict(ridge_fit(x[train], y[train], 4, lam), x[test])
                key = method if lam == .3 else method + "_ridge01"
                print(key, summarize(rows, pred))
                np.testing.assert_array_equal(pred, report["predictions"][key])
        print("matching full-model predictions, passes:", int(full["passes"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--selective", action="store_true")
    mode.add_argument("--compare-full", action="store_true")
    args = parser.parse_args()
    work = args.work
    data = (work / "data/dataset.jsonl").read_bytes()
    with np.load(work / "qwen_capture.npz") as archive:
        cache = dict(archive)
    if hashlib.sha256(data).hexdigest() != str(cache["sha"]):
        raise ValueError("capture belongs to different prompts")
    rows = [json.loads(line) for line in data.splitlines()]
    if args.compare_full:
        compare_full(rows, work, cache)
    else:
        evaluate(rows, cache, work / ("qwen_selective" if args.selective else "qwen_edit"),
                 SELECTIVE if args.selective else METHODS)
