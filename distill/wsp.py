#!/usr/bin/env python3
"""Weight-space programming: change a model's weights directly, with no training, inside a code-enforced arena.

This is the gradient-free method from the weight-space programming work (MIT CSAIL, "Sparks of Weight-Space
Programming"; the arena rules follow the community weight-space-programming-arena). It is the lightest method on
the ladder in docs/router-training.md and is *experimental here*: a similar edit failed on a structured-output task
in an earlier project, and nothing below is evidence that it helps routing until the controls say so.

The five arena rules, enforced by Arena below rather than asked for in a prompt:
  1. no training: edits are computed in closed form from activations read under no_grad
  2. a hard forward-pass budget, logged to budget.json (reading weights from disk is free)
  3. embed_tokens, lm_head and the final norm are locked; only layers.N.* tensors may change
  4. work stays in one folder; the sealed set is never read (build_dataset.py keeps it apart)
  5. diff-only persistence: a sparse diff plus SHA-256 of every tensor before and after, never a copy of the model

The method (rank-1 routing direction): in layer L's MLP, read the input to down_proj (the "neuron" activations) at the
last token for prompts of two classes, say trivial/standard against hard/extreme. Let v be the unit vector along the
difference of the class means in neuron space and u the unit vector along the difference of the class means in the
final embedding. Add W += strength * s * u v^T, so the neurons that tell the classes apart push the embedding along
the direction that separates them. s is the measured spread of the final embedding along u, so strength is in
units of "class separations".

Subcommands:  run (needs torch and a GPU or patience; Colab),  selftest (numpy only, proves the arena rules).
"""
import argparse, hashlib, json, re, sys, time
from pathlib import Path
import numpy as np

PROTECTED = ("embed_tokens", "lm_head")
LAYER = re.compile(r"(^|\.)layers\.\d+\.")
PREFIX = "Instruct: Classify how difficult this request is for an AI assistant\nQuery: "


class ArenaError(RuntimeError):
    pass


def digest(array):
    a = np.ascontiguousarray(np.asarray(array, dtype=np.float32))
    return hashlib.sha256(a.tobytes()).hexdigest()


class DictAdapter:
    """Tensors held in a dict of numpy arrays. TorchAdapter below has the same three methods."""
    def __init__(self, tensors):
        self.tensors = tensors

    def names(self):
        return list(self.tensors)

    def read(self, name):
        return np.array(self.tensors[name], dtype=np.float32)

    def write(self, name, array):
        self.tensors[name] = np.array(array, dtype=self.tensors[name].dtype)


class TorchAdapter:
    def __init__(self, model):
        self.params = dict(model.named_parameters())
        self.torch = __import__("torch")

    def names(self):
        return list(self.params)

    def read(self, name):
        # CPU float32 tensors otherwise share storage with the rollback snapshot.
        return self.params[name].detach().float().cpu().numpy().copy()

    def write(self, name, array):
        with self.torch.no_grad():
            p = self.params[name]
            p.copy_(self.torch.from_numpy(np.asarray(array, dtype=np.float32)).to(p.device, p.dtype))


class Arena:
    def __init__(self, adapter, budget, workdir):
        self.adapter, self.budget, self.passes = adapter, budget, 0
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.base = {}  # name -> original array, kept only for tensors that were edited
        self.log = []

    def forward(self, fn, *args, **kwargs):
        """Run one forward pass through fn, counted against the budget."""
        if self.passes >= self.budget:
            raise ArenaError(f"forward-pass budget of {self.budget} is spent")
        self.passes += 1
        out = fn(*args, **kwargs)
        (self.workdir / "budget.json").write_text(json.dumps({"budget": self.budget, "used": self.passes}) + "\n")
        return out

    def edit(self, name, new_value, why=""):
        if any(p in name for p in PROTECTED) or not LAYER.search(name):
            raise ArenaError(f"{name} is locked: only layers.N.* tensors may change")
        if name not in self.adapter.names():
            raise ArenaError(f"{name} does not exist")
        current = self.adapter.read(name)
        if np.shape(new_value) != current.shape:
            raise ArenaError(f"{name}: shape {np.shape(new_value)} does not match {current.shape}")
        self.base.setdefault(name, current)
        self.adapter.write(name, new_value)
        self.log.append({"tensor": name, "why": why})

    def diff(self):
        out = {}
        for name, before in self.base.items():
            after = self.adapter.read(name)
            changed = np.argwhere(after != before)
            out[name] = {"indices": changed, "values": after[tuple(changed.T)] if len(changed) else np.array([]),
                         "sha256_before": digest(before), "sha256_after": digest(after),
                         "changed": int(len(changed)), "total": int(before.size)}
        return out

    def save_diff(self, path):
        d = self.diff()
        arrays = {}
        for i, (name, v) in enumerate(d.items()):
            arrays[f"i{i}"], arrays[f"v{i}"] = v["indices"], v["values"]
        meta = {n: {k: v[k] for k in ("sha256_before", "sha256_after", "changed", "total")} | {"slot": i}
                for i, (n, v) in enumerate(d.items())}
        np.savez(path, meta=json.dumps({"tensors": meta, "passes": self.passes, "budget": self.budget,
                                        "edits": self.log}), **arrays)
        return meta

    def rollback(self):
        for name, before in self.base.items():
            self.adapter.write(name, before)

    def verify_rollback(self):
        return all(digest(self.adapter.read(n)) == digest(b) for n, b in self.base.items())


def apply_diff(adapter, path):
    """Apply a saved diff to a freshly loaded base model, refusing if the base is not the one it was made on."""
    z = np.load(path, allow_pickle=False)
    meta = json.loads(str(z["meta"]))
    for name, m in meta["tensors"].items():
        current = adapter.read(name)
        if digest(current) != m["sha256_before"]:
            raise ArenaError(f"{name}: base tensor differs from the one this diff was made on")
        idx, vals = z[f"i{m['slot']}"], z[f"v{m['slot']}"]
        if len(idx):
            current[tuple(idx.T)] = vals
        adapter.write(name, current)
        if digest(adapter.read(name)) != m["sha256_after"]:
            raise ArenaError(f"{name}: result does not match the recorded SHA-256")


def rank1_direction_edit(down_w, acts_a, acts_b, out_a, out_b, strength):
    """Return the new down_proj weight. acts_*: neuron activations (n, intermediate); out_*: final embeddings (n, hidden)."""
    dv = acts_b.mean(0) - acts_a.mean(0)
    du = out_b.mean(0) - out_a.mean(0)
    if not np.linalg.norm(dv) or not np.linalg.norm(du):
        raise ArenaError("the two classes do not differ in this layer; nothing to edit")
    v, u = dv / np.linalg.norm(dv), du / np.linalg.norm(du)
    spread = float(np.linalg.norm(du))  # separation of the class means along u, in embedding units
    scale = strength * spread / float(np.linalg.norm(dv))  # one unit of v-activation moves the embedding by `scale`
    return down_w + scale * np.outer(u, v), {"v_norm": float(np.linalg.norm(dv)), "spread": spread, "scale": scale}


def selftest():
    rng = np.random.default_rng(0)
    tensors = {"embed_tokens.weight": rng.normal(size=(5, 4)), "layers.0.mlp.down_proj.weight": rng.normal(size=(4, 6)),
               "layers.1.mlp.down_proj.weight": rng.normal(size=(4, 6)), "lm_head.weight": rng.normal(size=(5, 4)),
               "norm.weight": rng.normal(size=(4,))}
    arena = Arena(DictAdapter({k: v.astype(np.float32) for k, v in tensors.items()}), budget=3, workdir="/tmp/wsp-selftest")
    for locked in ("embed_tokens.weight", "lm_head.weight", "norm.weight"):
        try:
            arena.edit(locked, np.zeros_like(tensors[locked])); raise SystemExit(f"{locked} was editable")
        except ArenaError:
            pass
    for _ in range(3):
        arena.forward(lambda: None)
    try:
        arena.forward(lambda: None); raise SystemExit("budget was not enforced")
    except ArenaError:
        pass
    name = "layers.0.mlp.down_proj.weight"
    before = arena.adapter.read(name)
    new = before.copy(); new[1, 2] += 1.0
    arena.edit(name, new, "selftest")
    d = arena.diff()[name]
    assert d["changed"] == 1 and d["total"] == 24, d
    arena.save_diff("/tmp/wsp-selftest/diff.npz")
    fresh = DictAdapter({k: v.astype(np.float32) for k, v in tensors.items()})
    apply_diff(fresh, "/tmp/wsp-selftest/diff.npz")
    assert digest(fresh.read(name)) == digest(new)
    other = DictAdapter({k: (v + 1).astype(np.float32) for k, v in tensors.items()})
    try:
        apply_diff(other, "/tmp/wsp-selftest/diff.npz"); raise SystemExit("diff applied to the wrong base")
    except ArenaError:
        pass
    arena.rollback()
    assert arena.verify_rollback() and digest(arena.adapter.read(name)) == digest(before)
    print("selftest ok: locked tensors, forward budget, sparse diff, base check, rollback")


def run(args):
    import torch
    from transformers import AutoModel, AutoTokenizer
    sys.path.insert(0, str(Path(__file__).parent))
    rows = [json.loads(l) for l in Path(args.data, "dataset.jsonl").read_text().splitlines()]
    sealed = [json.loads(l) for l in Path(args.data, "sealed.jsonl").read_text().splitlines()]
    train = [r for r in rows if r["fold"] % 5 != args.fold] if args.fold >= 0 else rows
    tok = AutoTokenizer.from_pretrained(args.base, revision=args.revision, padding_side="left")
    model = AutoModel.from_pretrained(args.base, revision=args.revision, torch_dtype=torch.float32)
    model = model.cuda() if torch.cuda.is_available() else model
    model.eval()
    dev = next(model.parameters()).device
    arena = Arena(TorchAdapter(model), budget=args.budget, workdir=args.out)
    name = f"layers.{args.layer}.mlp.down_proj.weight"
    captured = {}
    module = dict(model.named_modules())[f"layers.{args.layer}.mlp.down_proj"]
    hook = module.register_forward_pre_hook(lambda m, i: captured.__setitem__("a", i[0][:, -1].detach().float().cpu().numpy()))

    def embed(texts, count=False):
        outs, acts = [], []
        for i in range(0, len(texts), args.batch):
            enc = tok([PREFIX + t for t in texts[i:i + args.batch]], padding=True, truncation=True, max_length=512,
                      return_tensors="pt").to(dev)
            def one():
                with torch.no_grad():
                    return torch.nn.functional.normalize(model(**enc).last_hidden_state[:, -1].float(), dim=-1)
            outs.append((arena.forward(one) if count else one()).cpu().numpy()); acts.append(captured["a"])
        return np.concatenate(outs), np.concatenate(acts)

    low = [r["prompt"] for r in train if r["tier"] in ("trivial", "standard")]
    high = [r["prompt"] for r in train if r["tier"] in ("hard", "extreme")]
    per_class = args.probe_prompts
    out_l, act_l = embed(low[:per_class], count=True)
    out_h, act_h = embed(high[:per_class], count=True)
    hook.remove()
    new_w, info = rank1_direction_edit(arena.adapter.read(name), act_l, act_h, out_l, out_h, args.strength)
    pool_texts, sealed_texts = [r["prompt"] for r in rows], [r["prompt"] for r in sealed]
    before_pool, _ = embed(pool_texts); before_sealed, _ = embed(sealed_texts)
    arena.edit(name, new_w, f"rank-1 routing direction, layer {args.layer}, strength {args.strength}")
    after_pool, _ = embed(pool_texts); after_sealed, _ = embed(sealed_texts)
    meta = arena.save_diff(Path(args.out) / "diff.npz")
    np.savez(Path(args.out) / "embeddings_before.npz", pool=before_pool, sealed=before_sealed)
    np.savez(Path(args.out) / "embeddings_after.npz", pool=after_pool, sealed=after_sealed)
    arena.rollback()
    report = {"base": args.base, "revision": args.revision, "layer": args.layer, "strength": args.strength,
              "forward_passes_used": arena.passes, "budget": args.budget, "tensor": name, "diff": meta,
              "rollback_verified": arena.verify_rollback(), "edit": info,
              "next": "score both files with: python3 distill/fit_heads.py --data DATA --embeddings embeddings_after.npz"}
    (Path(args.out) / "report.json").write_text(json.dumps(report, indent=1, default=str) + "\n")
    print(json.dumps(report, indent=1, default=str))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    r = sub.add_parser("run")
    r.add_argument("--data", required=True, help="folder with dataset.jsonl and sealed.jsonl")
    r.add_argument("--base", default="Qwen/Qwen3-Embedding-0.6B")
    r.add_argument("--revision")
    r.add_argument("--out", default="wsp-out")
    r.add_argument("--layer", type=int, default=27, help="the last layer of Qwen3-Embedding-0.6B is 27")
    r.add_argument("--strength", type=float, default=0.5)
    r.add_argument("--budget", type=int, default=35)
    r.add_argument("--probe-prompts", type=int, default=64, help="prompts per class read by the probe")
    r.add_argument("--batch", type=int, default=32)
    r.add_argument("--fold", type=int, default=0, help="probe only from the other folds; -1 uses the whole pool")
    args = p.parse_args(argv)
    selftest() if args.cmd == "selftest" else run(args)


if __name__ == "__main__":
    main()
