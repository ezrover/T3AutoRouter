#!/usr/bin/env python3
"""LoRA fine-tune an open-weights embedding model for routing. Runs on a GPU (Colab T4 or L4 is enough).

Method: the base model (default Qwen3-Embedding-0.6B) gets low-rank adapters on its attention projections and a
throwaway linear head. Both train on the tier labels (or a control, see --control). The adapters are then merged
into the base weights and the head is discarded, so what you keep is an ordinary embedding model of the same
architecture: export_gguf.py turns it into a GGUF the router loads with T3_ROUTER_MODEL_FILE, and the router fits
its usual ridge head on top. Nothing about the router's runtime changes.

Controls (run them; a gain that survives them is the only evidence the training helped):
  --control none     train on the real tier labels
  --control shuffle  train on shuffled labels (should not help held-out accuracy)
  --control uniform  train on uniform soft targets (the label-smoothing floor)

Hold-out: --fold K trains on every other fold of dataset.jsonl and reports accuracy on fold K, grouped by theme.
Use --fold -1 to train on the whole pool for a final model. Never train on sealed.jsonl.
"""
import argparse, hashlib, json, math, os, random, shutil, sys, time
from pathlib import Path

# Must match PREFIX in harness/skill/t3-router/t3route.py; tests/test_distill.py checks that they agree.
PREFIX = "Instruct: Classify how difficult this request is for an AI assistant\nQuery: "
TIERS = ["trivial", "standard", "hard", "extreme"]


def load_rows(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def split(rows, fold, folds=5):
    if fold < 0:
        return rows, []
    return [r for r in rows if r["fold"] % folds != fold], [r for r in rows if r["fold"] % folds == fold]


def targets(rows, control, seed):
    labels = [TIERS.index(r["tier"]) for r in rows]
    if control == "shuffle":
        random.Random(seed).shuffle(labels)
    return labels


def target_relative_ece(confs, target_probs, bins=15):
    """Equal-count target-relative ECE (SWE-Decision definition)."""
    pairs = sorted(zip(confs, target_probs), key=lambda x: x[0])
    n = len(pairs)
    if not n:
        return float("nan")
    b = min(bins, n)
    err = 0.0
    for k in range(b):
        lo = (k * n) // b
        hi = ((k + 1) * n) // b
        if hi > lo:
            c = sum(p[0] for p in pairs[lo:hi]) / (hi - lo)
            t = sum(p[1] for p in pairs[lo:hi]) / (hi - lo)
            err += ((hi - lo) / n) * abs(c - t)
    return err


def run_swe_decision(args, base, tok, ref_rows):
    """Bi-encoder Soft-CE LoRA fine-tune on uchicagobooth/SWE-Decision routing examples."""
    import torch
    from peft import LoraConfig, get_peft_model
    import swe_decision

    train_rows, train_manifest = swe_decision.load_routing_subset(
        split="train", max_rows=args.swe_decision_rows, max_options=args.swe_max_options,
        max_per_env=args.swe_max_per_env, seed=args.seed, revision=args.swe_revision,
    )
    val_rows, val_manifest = swe_decision.load_routing_subset(
        split="validation", max_rows=args.swe_val_rows, max_options=args.swe_max_options,
        max_per_env=2, seed=args.seed, revision=args.swe_revision,
    )
    overlap = {r["env_hash"] for r in train_rows} & {r["env_hash"] for r in val_rows}
    if overlap:
        raise ValueError(f"SWE-Decision train/validation question overlap: {len(overlap)} shared envs")
    rng = random.Random(args.seed)
    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    amp_dtype = torch.bfloat16 if use_bf16 else torch.float16
    scaler = torch.amp.GradScaler("cuda", enabled=not use_bf16)

    def encode_frozen(texts, max_len, micro_batch=256):
        char_cap = max_len * 6
        clipped = [t[:char_cap] if len(t) > char_cap else t for t in texts]
        vecs = []
        base.eval()
        with torch.inference_mode():
            for i in range(0, len(clipped), micro_batch):
                batch = tok(clipped[i : i + micro_batch], padding=True, truncation=True, max_length=max_len,
                            return_tensors="pt").to("cuda")
                with torch.amp.autocast("cuda", dtype=amp_dtype):
                    hidden = base(**batch).last_hidden_state[:, -1]
                vecs.append(torch.nn.functional.normalize(hidden.float(), dim=-1).to(torch.float16).cpu())
        return torch.cat(vecs, dim=0)

    # Pre-encode all unique compact option histories on the unwrapped base model (no PEFT overhead).
    opt_bank = None
    if not args.train_options:
        t0 = time.time()
        unique_opts = {}
        for split_rows in (train_rows, val_rows):
            for r in split_rows:
                r["opt_ids"] = [unique_opts.setdefault(o, len(unique_opts)) for o in r["options"]]
        opt_list = [None] * len(unique_opts)
        for text, idx in unique_opts.items():
            opt_list[idx] = text
        chunks = []
        for i in range(0, len(opt_list), 2048):
            chunks.append(encode_frozen(opt_list[i : i + 2048], args.swe_opt_max_len, micro_batch=256))
            if (i // 2048 + 1) % 5 == 0 or i + 2048 >= len(opt_list):
                print(f"pre-encoded {min(i + 2048, len(opt_list))}/{len(opt_list)} unique options ({time.time() - t0:.0f}s)", flush=True)
        opt_bank = torch.cat(chunks, dim=0)
        print(f"pre-encoded {len(opt_list)} unique options in {time.time() - t0:.1f}s", flush=True)

    model = get_peft_model(base, LoraConfig(r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.05,
                                            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"]))
    logit_scale = torch.nn.Parameter(torch.tensor(math.log(20.0), device="cuda", dtype=torch.float32))
    params = [q for q in model.parameters() if q.requires_grad] + [logit_scale]
    trainable = sum(q.numel() for q in params)
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.01)

    def pooled(texts, max_len, no_grad=False, micro_batch=64):
        char_cap = max_len * 6
        clipped = [t[:char_cap] if len(t) > char_cap else t for t in texts]
        if no_grad:
            vecs = []
            with torch.no_grad():
                for i in range(0, len(clipped), micro_batch):
                    batch = tok(clipped[i : i + micro_batch], padding=True, truncation=True, max_length=max_len,
                                return_tensors="pt").to("cuda")
                    with torch.amp.autocast("cuda", dtype=amp_dtype):
                        hidden = model(**batch).last_hidden_state[:, -1]
                    vecs.append(torch.nn.functional.normalize(hidden.float(), dim=-1))
            return torch.cat(vecs, dim=0)
        batch = tok(clipped, padding=True, truncation=True, max_length=max_len, return_tensors="pt").to("cuda")
        with torch.amp.autocast("cuda", dtype=amp_dtype):
            hidden = model(**batch).last_hidden_state[:, -1]
        return torch.nn.functional.normalize(hidden.float(), dim=-1)

    def batch_logits(chunk, train_mode=False):
        q_texts = [PREFIX + r["env"] for r in chunk]
        q_vecs = pooled(q_texts, args.max_len, no_grad=not train_mode)
        scale = logit_scale.exp().clamp(1.0, 100.0)
        if opt_bank is not None:
            flat_ids = [idx for r in chunk for idx in r["opt_ids"]]
            o_vecs = opt_bank[flat_ids].to(device="cuda", dtype=torch.float32)
        else:
            o_texts = [o for r in chunk for o in r["options"]]
            o_vecs = pooled(o_texts, args.swe_opt_max_len, no_grad=not train_mode)
        out = []
        pos = 0
        for i, r in enumerate(chunk):
            k = len(r["options"])
            out.append((q_vecs[i : i + 1] @ o_vecs[pos : pos + k].T).squeeze(0) * scale)
            pos += k
        return out

    def evaluate(rows):
        model.eval()
        ce_sum = implied_hit = gold_hit = chance_sum = uni_ce_sum = 0.0
        confs, t_probs = [], []
        with torch.no_grad():
            for i in range(0, len(rows), args.batch):
                chunk = rows[i : i + args.batch]
                for r, logits in zip(chunk, batch_logits(chunk, train_mode=False)):
                    k = len(r["options"])
                    chance_sum += 1.0 / k
                    uni_ce_sum += math.log2(k)
                    log_p = torch.log_softmax(logits, dim=-1)
                    probs = log_p.exp()
                    tgt = torch.tensor(r["probs"], device="cuda", dtype=torch.float32)
                    ce_sum += float(-(tgt * log_p).sum())
                    pred = int(probs.argmax())
                    implied = int(tgt.argmax())
                    implied_hit += int(pred == implied)
                    gold_hit += int(pred == r["gold_idx"])
                    confs.append(float(probs[pred]))
                    t_probs.append(float(tgt[pred]))
        n = max(len(rows), 1)
        return {
            "n": len(rows),
            "distinct_envs": len({r["env_hash"] for r in rows}),
            "ce_bits": round((ce_sum / n) / math.log(2.0), 4),
            "uniform_ce_bits": round(uni_ce_sum / n, 4),
            "target_relative_ece": round(target_relative_ece(confs, t_probs), 4),
            "implied_acc": round(implied_hit / n, 4),
            "gold_acc": round(gold_hit / n, 4),
            "chance_acc": round(chance_sum / n, 4),
            "logit_scale": round(float(logit_scale.detach().exp()), 3),
        }

    before = evaluate(val_rows)
    print("before_val", json.dumps(before), flush=True)

    started = time.time()
    order = list(range(len(train_rows)))
    grad_accum = max(1, args.grad_accum)
    total_steps = math.ceil(len(order) / args.batch)
    for epoch in range(args.epochs):
        rng.shuffle(order)
        model.train()
        opt.zero_grad()
        running, steps = 0.0, 0
        for step_idx, i in enumerate(range(0, len(order), args.batch), 1):
            chunk = [train_rows[j] for j in order[i : i + args.batch]]
            logits_list = batch_logits(chunk, train_mode=True)
            losses = []
            for r, logits in zip(chunk, logits_list):
                p = list(r["probs"])
                if args.control == "uniform":
                    p = [1.0 / len(p)] * len(p)
                elif args.control == "shuffle":
                    rng.shuffle(p)
                tgt = torch.tensor(p, device="cuda", dtype=torch.float32)
                losses.append(-(tgt * torch.log_softmax(logits, dim=-1)).sum())
            loss = torch.stack(losses).mean() / grad_accum
            scaler.scale(loss).backward()
            running += float(loss.detach()) * grad_accum
            steps += 1
            if step_idx % grad_accum == 0 or i + args.batch >= len(order):
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(params, 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad()
            if step_idx % 100 == 0:
                elapsed = time.time() - started
                eta = elapsed * (total_steps - step_idx) / max(step_idx, 1)
                print(f"epoch {epoch + 1}/{args.epochs} step {step_idx}/{total_steps} avg_loss {running / steps:.4f} scale {float(logit_scale.detach().exp()):.2f} elapsed {elapsed:.0f}s eta {eta:.0f}s", flush=True)
        print(f"epoch {epoch + 1}/{args.epochs} done avg_loss {running / max(steps, 1):.4f}", flush=True)

    after = evaluate(val_rows)
    print("after_val", json.dumps(after), flush=True)
    return model, {
        "task": "swe-decision-routing",
        "base": args.base,
        "revision": args.revision,
        "control": args.control,
        "train_rows": len(train_rows),
        "val_rows": len(val_rows),
        "trainable_parameters": trainable,
        "seed": args.seed,
        "seconds": round(time.time() - started),
        "smoke": args.smoke,
        "swe_train_manifest": train_manifest,
        "swe_val_manifest": val_manifest,
        "val_before": before,
        "val_after": after,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", default="dataset.jsonl")
    p.add_argument("--base", default="Qwen/Qwen3-Embedding-0.6B")
    p.add_argument("--revision", help="pin the base model to a commit SHA (recorded in report.json)")
    p.add_argument("--out", default="out")
    p.add_argument("--fold", type=int, default=0)
    p.add_argument("--epochs", type=int, default=4)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--batch", type=int, default=4)
    p.add_argument("--grad-accum", type=int, default=1)
    p.add_argument("--max-len", type=int, default=512)
    p.add_argument("--control", choices=["none", "shuffle", "uniform"], default="none")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--smoke", action="store_true", help="a few steps, to prove the job runs")
    p.add_argument("--swe-decision-rows", type=int, default=0,
                   help="if > 0, stream this many routing rows from uchicagobooth/SWE-Decision and train with Soft CE")
    p.add_argument("--swe-val-rows", type=int, default=1000)
    p.add_argument("--swe-max-options", type=int, default=4)
    p.add_argument("--swe-max-per-env", type=int, default=5)
    p.add_argument("--swe-opt-max-len", type=int, default=256)
    p.add_argument("--swe-revision", default="f3becfe006f71916ec3738db199e8220ef7fa234")
    p.add_argument("--train-options", action="store_true", help="also backprop through SWE-Decision option texts (slower)")
    p.add_argument("--no-grad-ckpt", action="store_true", help="disable gradient checkpointing for faster small-context runs")
    args = p.parse_args(argv)

    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModel, AutoTokenizer

    random.seed(args.seed); torch.manual_seed(args.seed)
    rows = load_rows(args.data)
    tok = AutoTokenizer.from_pretrained(args.base, revision=args.revision, padding_side="left")
    if torch.cuda.is_available() and torch.cuda.is_bf16_supported():
        dtype = torch.bfloat16
    elif args.swe_decision_rows > 0:
        dtype = torch.float16
    else:
        dtype = torch.float32
    base = AutoModel.from_pretrained(args.base, revision=args.revision, torch_dtype=dtype).cuda()
    if not args.no_grad_ckpt:
        # Recompute activations in the backward pass: a 16 GB T4 runs out of memory on 8 x 512 tokens without it.
        base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        base.enable_input_require_grads()
    if args.swe_decision_rows > 0:
        if args.smoke:
            args.swe_decision_rows = min(args.swe_decision_rows, 32)
            args.swe_val_rows = min(args.swe_val_rows, 16)
            args.epochs = 1
        model, report = run_swe_decision(args, base, tok, rows)
    else:
        model = get_peft_model(base, LoraConfig(r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.05,
                                                target_modules=["q_proj", "k_proj", "v_proj", "o_proj"]))
        train, test = split(rows, args.fold)
        y_train = targets(train, args.control, args.seed)
        if args.smoke:
            train, y_train, test = train[:16], y_train[:16], test[:16]
            args.epochs = 1
        head = torch.nn.Linear(base.config.hidden_size, len(TIERS)).cuda().float()
        logit_scale = torch.nn.Parameter(torch.tensor(math.log(20.0), device="cuda", dtype=torch.float32))
        params = [q for q in model.parameters() if q.requires_grad] + list(head.parameters()) + [logit_scale]
        trainable = sum(q.numel() for q in params)
        opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.01)

        def pooled(texts):
            batch = tok([PREFIX + t for t in texts], padding=True, truncation=True, max_length=args.max_len,
                        return_tensors="pt").to("cuda")
            hidden = model(**batch).last_hidden_state[:, -1]  # left padding: the last position is the last token
            return torch.nn.functional.normalize(hidden.float(), dim=-1)

        soft_targets = None
        if train and all(isinstance(r.get("target"), list) and len(r["target"]) == len(TIERS) for r in train):
            soft_targets = [list(r["target"]) for r in train]
            if args.control == "shuffle":
                random.Random(args.seed).shuffle(soft_targets)

        def loss_for(idx):
            logits = head(pooled([train[j]["prompt"] for j in idx])) * logit_scale.exp().clamp(1.0, 100.0)
            if args.control == "uniform":
                return -torch.log_softmax(logits, -1).mean()
            if soft_targets is not None:
                tgt = torch.tensor([soft_targets[j] for j in idx], device="cuda", dtype=torch.float32)
                return -(tgt * torch.log_softmax(logits, -1)).sum(-1).mean()
            return torch.nn.functional.cross_entropy(logits, torch.tensor([y_train[j] for j in idx]).cuda())

        started = time.time()
        order = list(range(len(train)))
        for epoch in range(args.epochs):
            random.shuffle(order)
            model.train()
            for i in range(0, len(order), args.batch):
                idx = order[i:i + args.batch]
                loss = loss_for(idx)
                loss.backward(); opt.step(); opt.zero_grad()
            print(f"epoch {epoch + 1}/{args.epochs} loss {float(loss):.4f}", flush=True)

        report = {"base": args.base, "revision": args.revision, "control": args.control, "fold": args.fold,
                  "train_rows": len(train), "trainable_parameters": trainable, "seed": args.seed,
                  "seconds": round(time.time() - started), "smoke": args.smoke}
        if test:
            model.eval(); correct = near = 0; ce_sum = 0.0; confs = []; hits = []
            with torch.no_grad():
                for i in range(0, len(test), args.batch):
                    chunk = test[i:i + args.batch]
                    logits = head(pooled([r["prompt"] for r in chunk])) * logit_scale.exp().clamp(1.0, 100.0)
                    log_p = torch.log_softmax(logits, -1)
                    probs = log_p.exp()
                    pred = probs.argmax(-1).tolist()
                    truth = [TIERS.index(r["tier"]) for r in chunk]
                    for j, (a, b) in enumerate(zip(pred, truth)):
                        correct += int(a == b); near += int(abs(a - b) <= 1)
                        ce_sum += float(-log_p[j, b])
                        confs.append(float(probs[j, a])); hits.append(float(a == b))
            report.update(heldout_rows=len(test), heldout_exact=correct / len(test),
                          heldout_within_one=near / len(test),
                          heldout_ce_bits=round((ce_sum / len(test)) / math.log(2.0), 4),
                          heldout_ece=round(target_relative_ece(confs, hits), 4))
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    merged = model.merge_and_unload()
    merged.save_pretrained(out / "merged", safe_serialization=True)
    # Copy the base tokenizer files as published: a re-saved tokenizer config can fail llama.cpp's converter.
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import EntryNotFoundError
    for name in ["tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt"]:
        try:
            shutil.copy(hf_hub_download(args.base, name, revision=args.revision), out / "merged" / name)
        except EntryNotFoundError:  # a file this base does not have
            print("tokenizer file not in base:", name)
    sums = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((out / "merged").glob("*.safetensors"))}
    report["merged_sha256"] = sums
    # A reference set of embeddings from the merged model, for the GGUF parity check on your own machine.
    refs = [r["prompt"] for r in rows[:16]]
    with torch.no_grad():
        vectors = torch.nn.functional.normalize(merged(**tok([PREFIX + t for t in refs], padding=True, truncation=True,
                                                             max_length=args.max_len, return_tensors="pt").to("cuda")
                                                       ).last_hidden_state[:, -1].float(), dim=-1).cpu().tolist()
    (out / "reference_embeddings.json").write_text(json.dumps({"prompts": refs, "vectors": vectors}))
    (out / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
