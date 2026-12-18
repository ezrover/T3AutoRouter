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
import argparse, hashlib, json, os, random, shutil, sys, time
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
    p.add_argument("--max-len", type=int, default=512)
    p.add_argument("--control", choices=["none", "shuffle", "uniform"], default="none")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--smoke", action="store_true", help="a few steps, to prove the job runs")
    args = p.parse_args(argv)

    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModel, AutoTokenizer

    random.seed(args.seed); torch.manual_seed(args.seed)
    rows = load_rows(args.data)
    train, test = split(rows, args.fold)
    y_train = targets(train, args.control, args.seed)
    if args.smoke:
        train, y_train, test = train[:16], y_train[:16], test[:16]
        args.epochs = 1
    tok = AutoTokenizer.from_pretrained(args.base, revision=args.revision, padding_side="left")
    dtype = torch.bfloat16 if torch.cuda.is_available() and torch.cuda.is_bf16_supported() else torch.float32
    base = AutoModel.from_pretrained(args.base, revision=args.revision, torch_dtype=dtype).cuda()
    # Recompute activations in the backward pass: a 16 GB T4 runs out of memory on 8 x 512 tokens without it.
    base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    base.enable_input_require_grads()
    model = get_peft_model(base, LoraConfig(r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.05,
                                            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"]))
    head = torch.nn.Linear(base.config.hidden_size, len(TIERS)).cuda().float()
    params = [q for q in model.parameters() if q.requires_grad] + list(head.parameters())
    trainable = sum(q.numel() for q in params)
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.01)

    def pooled(texts):
        batch = tok([PREFIX + t for t in texts], padding=True, truncation=True, max_length=args.max_len,
                    return_tensors="pt").to("cuda")
        hidden = model(**batch).last_hidden_state[:, -1]  # left padding: the last position is the last token
        return torch.nn.functional.normalize(hidden.float(), dim=-1)

    def loss_for(texts, labels):
        logits = head(pooled(texts)) * 20  # embeddings are unit length; scale so the softmax can sharpen
        if args.control == "uniform":
            return -torch.log_softmax(logits, -1).mean()
        return torch.nn.functional.cross_entropy(logits, torch.tensor(labels).cuda())

    started = time.time()
    order = list(range(len(train)))
    for epoch in range(args.epochs):
        random.shuffle(order)
        model.train()
        for i in range(0, len(order), args.batch):
            idx = order[i:i + args.batch]
            loss = loss_for([train[j]["prompt"] for j in idx], [y_train[j] for j in idx])
            loss.backward(); opt.step(); opt.zero_grad()
        print(f"epoch {epoch + 1}/{args.epochs} loss {float(loss):.4f}", flush=True)

    report = {"base": args.base, "revision": args.revision, "control": args.control, "fold": args.fold,
              "train_rows": len(train), "trainable_parameters": trainable, "seed": args.seed,
              "seconds": round(time.time() - started), "smoke": args.smoke}
    if test:
        model.eval(); correct = near = 0
        with torch.no_grad():
            for i in range(0, len(test), args.batch):
                chunk = test[i:i + args.batch]
                pred = head(pooled([r["prompt"] for r in chunk])).argmax(-1).tolist()
                truth = [TIERS.index(r["tier"]) for r in chunk]
                correct += sum(a == b for a, b in zip(pred, truth)); near += sum(abs(a - b) <= 1 for a, b in zip(pred, truth))
        report.update(heldout_rows=len(test), heldout_exact=correct / len(test), heldout_within_one=near / len(test))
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
