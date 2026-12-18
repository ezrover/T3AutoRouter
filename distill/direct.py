"""Measure a single constrained tier token with no demonstrations or fitted head."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, "/content")
from wsp import Arena, TorchAdapter

models = {
    "HuggingFaceTB/SmolLM2-135M-Instruct": "12fd25f77366fa6b3b4b768ec3050bf629380bac",
    "HuggingFaceTB/SmolLM2-360M-Instruct": "a10cc1512eabd3dde888204e902eca88bddb4951",
    "Qwen/Qwen2.5-0.5B-Instruct": "7ae557604adf67be50417f59c2c2f167def9a775",
}
data = Path("/content/dataset.jsonl").read_bytes()
out = {"sha": hashlib.sha256(data).hexdigest()}
instruction = """Rate the difficulty of the request. Reply with just one letter.
A: trivial, quick fact, rename or typo
B: standard, routine implementation or ordinary bug
C: hard, complex debugging, security or design across components
D: extreme, novel research, proof or system-wide redesign
Request: """
print(torch.cuda.get_device_name())
for name, revision in models.items():
    tok = AutoTokenizer.from_pretrained(name, revision=revision, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(name, revision=revision,
                                                torch_dtype=torch.float16).cuda().eval().requires_grad_(False)
    arena = Arena(TorchAdapter(model), 35, "/content/direct")
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    choices = [tok.encode(c, add_special_tokens=False) for c in "ABCD"]
    assert all(len(c) == 1 for c in choices)
    prompts = [tok.apply_chat_template([{"role": "user", "content": instruction + json.loads(line)["prompt"]}],
                                       tokenize=False, add_generation_prompt=True) for line in data.splitlines()]
    scores = []
    with torch.no_grad():
        for start in range(0, len(prompts), 16):
            batch = tok(prompts[start:start+16], padding=True, add_special_tokens=False,
                        return_tensors="pt").to("cuda")
            logits = arena.forward(model, **batch, use_cache=False, logits_to_keep=1).logits
            scores.append(logits[:, -1, [c[0] for c in choices]].float().cpu().numpy())
    out[name] = np.concatenate(scores)
    out[name + "_revision"] = revision
    print(name, model.num_parameters(), arena.passes, flush=True)
np.savez("/content/direct.npz", **out)
