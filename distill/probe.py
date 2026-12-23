"""Keep label vectors frozen and edit only the last feed-forward projection."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

sys.path.insert(0, "/content")
from fit_heads import TIERS, grouped_folds
from tiny_score import MODELS, labels, unit
from wsp import Arena, TorchAdapter, apply_diff



def intervention(x, y, anchors, strategy, vectors):
    """Contrast class means, optionally accounting for neuron variance or tier order."""
    targets = np.eye(4)[y]
    if strategy in ("shuffle", "shuffle_errors"):
        targets = np.random.default_rng(42).permutation(targets)
    if strategy == "uniform":
        targets[:] = .25
    if strategy == "ordinal":
        axis = np.arange(4) - 1.5
        targets = np.outer(targets @ axis, axis) / (axis @ axis)
    centered = x - x.mean(0)
    if strategy in ("errors", "decorrelate", "shuffle_errors"):
        # Route only incorrect margins back toward the fixed anchor for their tier.
        scores = vectors @ anchors.T
        best_other = (scores - 2 * targets).argmax(1)
        gap = (scores * targets).sum(1) - scores[np.arange(len(y)), best_other]
        correction = (targets - np.eye(4)[best_other]) * np.maximum(.04 - gap[:, None], 0)
        selected = np.argsort(np.linalg.norm(centered.T @ correction, axis=1))[-384:]
        a = x[:, selected]
        if strategy != "errors":
            # Whiten correlated activation directions before superposing the edits.
            gram = a.T @ a
            a = np.linalg.solve(gram + .1 * np.eye(len(selected)), a.T).T
        delta = np.zeros((anchors.shape[1], x.shape[1]))
        delta[:, selected] = (correction @ anchors).T @ a
        return delta * (1.6 / max(np.linalg.norm(x @ delta.T, axis=1).mean(), 1e-9))
    contrasts = (targets - targets.mean(0)).T @ centered / len(x)
    if strategy == "standardize":
        contrasts /= centered.var(0) + .0001
    strength = np.linalg.norm(contrasts, axis=0)
    chosen = np.argsort(strength)[-96:]
    directions = np.zeros_like(contrasts)
    directions[:, chosen] = contrasts[:, chosen]
    # Remove the mean activation so label frequency alone cannot push every prompt up.
    mean = x.mean(0)[chosen]
    directions[:, chosen] -= np.outer(directions[:, chosen] @ mean, mean) / (mean @ mean)
    delta = (anchors - anchors.mean(0)).T @ directions
    return delta * (.8 / max(np.linalg.norm(x @ delta.T, axis=1).mean(), 1e-9))


@torch.no_grad()
def main(work, base, data, methods):
    rows = [json.loads(line) for line in data.splitlines()]
    y = np.array([TIERS.index(r["tier"]) for r in rows])
    tok = AutoTokenizer.from_pretrained(base, revision=MODELS[base])
    model = AutoModel.from_pretrained(base, revision=MODELS[base]).cuda().eval().requires_grad_(False)
    adapter = TorchAdapter(model)
    # Expose just the approved BERT tensor under the arena's layer naming convention.
    name = "layers.11.output.dense.weight"
    adapter.params = {name: model.encoder.layer[11].output.dense.weight}
    original = adapter.read(name)
    arena = Arena(adapter, 35, work)
    texts = labels + [r["prompt"] for r in rows]
    activations = []

    def encode(prompts, capture=False):
        batch = tok(prompts, padding=True, truncation=True, max_length=256, return_tensors="pt").to("cuda")
        mask = batch.attention_mask.unsqueeze(-1)

        def pool(h):
            if base.startswith("BAAI"):
                return h[:, 0]
            return (h * mask).sum(1) / mask.sum(1)

        if capture:
            hook = model.encoder.layer[11].output.dense.register_forward_pre_hook(
                lambda _, args: activations.append(pool(args[0]).cpu().numpy()))
        hidden = arena.forward(model, **batch).last_hidden_state
        if capture:
            hook.remove()
        return pool(hidden).cpu().numpy()

    vectors = unit(np.concatenate([encode(texts[i:i+32], True) for i in range(0, len(texts), 32)]).astype(float))
    anchors = vectors[:4]
    x = np.concatenate(activations)[4:].astype(float)

    def predict(indices):
        hidden = encode([rows[i]["prompt"] for i in indices])
        return (unit(hidden) @ anchors.T).argmax(1)

    results = {"base": (vectors[4:] @ anchors.T).argmax(1).tolist()}
    for strategy in methods:
        predictions = np.empty_like(y)
        for fold, (train, test) in enumerate(grouped_folds(rows, 5)):
            delta = intervention(x[train], y[train], anchors, strategy, vectors[4:][train])
            arena.edit(name, original + delta, strategy)
            try:
                predictions[test] = predict(test)
                if strategy == methods[0] and fold == 0:
                    path = work / "fold0.npz"
                    arena.save_diff(path)
                    arena.rollback()
                    apply_diff(adapter, path)
                    np.testing.assert_array_equal(predict(test), predictions[test])
            finally:
                arena.rollback()
                if not arena.verify_rollback():
                    raise RuntimeError("rollback failed")
                np.testing.assert_array_equal(adapter.read(name), original)
        results[strategy] = predictions.tolist()
        print(strategy, int((predictions == y).sum()), "severe", int((y - predictions >= 2).sum()),
              "passes", arena.passes, flush=True)
    if results["uniform"] != results["base"]:
        raise RuntimeError("uniform control changed predictions")
    return dict(results=results, revision=MODELS[base], passes=arena.passes,
                diff=np.frombuffer((work / "fold0.npz").read_bytes(), dtype=np.uint8))


data = Path("/content/dataset.jsonl").read_bytes()
packed = {"sha": hashlib.sha256(data).hexdigest()}
stage = os.environ.get("EXPERIMENT", "probe")
models = ("BAAI/bge-small-en-v1.5", "sentence-transformers/all-MiniLM-L12-v2")
methods = ("contrast", "standardize", "ordinal", "shuffle", "uniform")
if stage == "correct":
    models = models[1:]
    methods = ("decorrelate", "errors", "contrast", "shuffle_errors", "uniform")
for base in models:
    print(base, flush=True)
    result = main(Path("/content") / base, base, data, methods)
    packed[base + "_diff"] = result.pop("diff")
    packed[base] = json.dumps(result)
np.savez_compressed("/content/" + stage + ".npz", **packed)
