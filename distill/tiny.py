"""Colab development screen. Do not upload holdout data."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

sys.path.insert(0, "/content")
from wsp import Arena, TorchAdapter

from tiny_score import MODELS, labels
data = Path("/content/dataset.jsonl").read_bytes()
texts = labels + [json.loads(line)["prompt"] for line in data.splitlines()]
out = {"sha": hashlib.sha256(data).hexdigest()}
print(torch.cuda.get_device_name(), flush=True)
for name, revision in MODELS.items():
    tok = AutoTokenizer.from_pretrained(name, revision=revision)
    model = AutoModel.from_pretrained(name, revision=revision).eval().cuda().requires_grad_(False)
    arena = Arena(TorchAdapter(model), 35, "/content/probe")
    block = model.encoder.layer[-1].output
    captures = []

    def capture(module, args, result):
        captures.append(args[0].cpu())

    handle = block.dense.register_forward_hook(capture)
    vectors = []
    with torch.no_grad():
        for start in range(0, len(texts), 32):
            batch = tok(texts[start:start+32], padding=True, truncation=True,
                        max_length=256, return_tensors="pt").to("cuda")
            hidden = arena.forward(model, **batch).last_hidden_state
            mask = batch.attention_mask.unsqueeze(-1)
            pooled = hidden[:, 0] if name.startswith("BAAI") else (hidden * mask).sum(1) / mask.sum(1)
            vectors.append(pooled.cpu())
            active = mask.cpu().bool().squeeze(-1)
            if name.startswith("BAAI"):
                active[:, 1:] = False
            captures[-1] = captures[-1][active]
            out.setdefault(name + "_lengths", []).extend(active.sum(1).tolist())
    handle.remove()
    out[name] = torch.cat(vectors).numpy()
    out[name + "_acts"] = torch.cat(captures).numpy().astype(np.float16)
    out[name + "_weight"] = block.dense.weight.cpu().numpy()
    out[name + "_revision"] = revision
    print(name, model.num_parameters(), arena.passes, flush=True)
np.savez_compressed("/content/tiny.npz", **out)
