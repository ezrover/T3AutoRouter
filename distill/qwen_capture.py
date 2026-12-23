"""Capture the exact final projection boundary for gradient-free Qwen edits."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

sys.path.insert(0, "/content")
from wsp import Arena, PREFIX, TorchAdapter

base = "Qwen/Qwen3-Embedding-0.6B"
revision = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
data = Path("/content/dataset.jsonl").read_bytes()
texts = [PREFIX + json.loads(line)["prompt"] for line in data.splitlines()]
tok = AutoTokenizer.from_pretrained(base, revision=revision, padding_side="left")
model = AutoModel.from_pretrained(base, revision=revision, torch_dtype=torch.float32).cuda()
model.eval().requires_grad_(False)
adapter = TorchAdapter(model)
arena = Arena(adapter, 35, "/content/capture")
name = "layers.27.mlp.down_proj.weight"
print(torch.cuda.get_device_name(), name, flush=True)
captured = {"acts": [], "projected": [], "residual_sum": [], "vectors": []}


def save(key, x):
    captured[key].append(x[:, -1].detach().float().cpu().numpy().copy())


def projection(module, args, result):
    save("acts", args[0])
    save("projected", result)


h = model.layers[27].mlp.down_proj.register_forward_hook(projection)
n = model.norm.register_forward_pre_hook(lambda module, args: save("residual_sum", args[0]))
with torch.no_grad():
    repository_tasks = "passes" in json.loads(data.splitlines()[0]) and "tier" not in json.loads(data.splitlines()[0])
    size = 8 if repository_tasks else 32
    options = dict(truncation=True, max_length=1024) if repository_tasks else {}
    for start in range(0, len(texts), size):
        batch = tok(texts[start:start+size], padding=True, **options,
                    return_tensors="pt").to("cuda")
        print(start, batch.input_ids.shape, flush=True)
        output = arena.forward(model, **batch, use_cache=False)
        save("vectors", torch.nn.functional.normalize(output.last_hidden_state, dim=-1))
h.remove()
n.remove()
arrays = {key: np.concatenate(values) for key, values in captured.items()}
original = adapter.read(name)
norm = adapter.read("norm.weight")
stage = os.environ.get("EXPERIMENT", "qwen_capture")
if stage == "qwen_verify":
    from fit_heads import grouped_folds
    from qwen_edit import edit

    rows = [json.loads(line) for line in data.splitlines()]
    verified = {"base_vectors": arrays["vectors"]}
    for fold, (train, test) in enumerate(grouped_folds(rows, 5)):
        new = edit(original, arrays["acts"][train].astype(float),
                   (arrays["residual_sum"][train] * norm).astype(float), None, norm, "domain")
        arena.edit(name, new, f"selective centering fold {fold}")
        try:
            vectors = []
            with torch.no_grad():
                for start in range(0, len(texts), 35):
                    batch = tok(texts[start:start+35], padding=True, return_tensors="pt").to("cuda")
                    result = arena.forward(model, **batch, use_cache=False)
                    vectors.append(torch.nn.functional.normalize(
                        result.last_hidden_state[:, -1], dim=-1).cpu().numpy())
            verified[f"fold{fold}"] = np.concatenate(vectors)
            print("verified fold", fold, arena.passes, flush=True)
        finally:
            arena.rollback()
            np.testing.assert_array_equal(adapter.read(name), original)
    arrays = verified
else:
    arrays.update(weight=original, norm=norm)
np.savez_compressed(f"/content/{stage}.npz", sha=hashlib.sha256(data).hexdigest(),
                    base=base, revision=revision, passes=arena.passes, name=name, **arrays)
