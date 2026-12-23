#!/usr/bin/env python3
"""Check the router against public datasets. Downloads them to evals/external/ on first use."""
import csv, json, random, subprocess, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
import engine, t3route

# Long dataset questions can take more than a minute on CPU. Evaluations
# run outside the 120-second interactive hook.
t3route.EMBED_TIMEOUT = 300
T = t3route.TIERS
HF = "https://huggingface.co/datasets/"


def fetch(dataset, name):
    target = HERE / "external" / name.split("/")[-1]
    if not target.exists():
        target.parent.mkdir(exist_ok=True)
        with engine.atomic_output(target) as temp:
            urllib.request.urlretrieve(f"{HF}{dataset}/resolve/main/{name}", temp)
    return target


def tier(prompt):
    return T.index(t3route.decide(prompt, strict=True)["tier"])


def tamarillo():
    """Apache-2.0. Label 0 needs a strong model, 2 a small one. English, ties left out."""
    path = fetch("Tamarillo/prompt-routing-complexity-2026", "data/phi4_ood_test.jsonl")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    print("tamarillo fields:", sorted(rows[0]))
    rows = [r for r in rows if r["language"] == "english" and r["label"] in (0, 2)]
    text = lambda r: r.get("prompt") or r.get("text")
    got = [(tier(text(r)) >= 2, r["label"] == 0) for r in rows]
    for name, want in (("needs a strong model", True), ("small model is enough", False)):
        part = [g for g, w in got if w == want]
        print(f"  {name}: {sum(g == want for g in part)}/{len(part)} agree")
    print(f"  overall {sum(g == w for g, w in got)}/{len(got)}")


def autobench():
    """CC-BY-4.0, AutoBench. 252 questions with a difficulty column."""
    path = fetch("AutoBench/router-benchmark-2026-10", "questions.csv")
    with path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    print("autobench columns:", list(rows[0]))
    text_key = next(k for k in ("question", "prompt", "text") if k in rows[0])
    by = {}
    for r in rows:
        by.setdefault(r["difficulty"], []).append(tier(r[text_key]))
    for level, tiers in sorted(by.items()):
        print(f"  {level:10} n={len(tiers):3} " + " ".join(f"{t}={tiers.count(i)}" for i, t in enumerate(T)))


def agentlans(sample=300):
    """CC-BY-4.0, agentlans. Difficulty 0..1 averaged from eight small models' ratings."""
    path = fetch("agentlans/prompt-difficulty", "difficulty.jsonl.zst")
    lines = subprocess.run(["zstd", "-dc", str(path)], capture_output=True, encoding="utf-8", check=True).stdout.splitlines()
    rows = [json.loads(line) for line in random.Random(7).sample(lines, sample)]
    xs = [tier(r["prompt"]) for r in rows]
    ys = [r["transformed_difficulty"] for r in rows]

    def ranks(values):
        order = sorted(values)
        return [order.index(v) + (order.count(v) - 1) / 2 for v in values]

    a, b = ranks(xs), ranks(ys)
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    rho = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (
        sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    print(f"agentlans sample={sample} rank correlation {rho:.2f}")
    for i, name in enumerate(T):
        part = [y for x, y in zip(xs, ys) if x == i]
        if part:
            print(f"  {name:9} n={len(part):3} mean difficulty {sum(part) / len(part):.2f}")


failed = False
for check in (tamarillo, autobench, agentlans):
    try:
        check()
    except Exception as error:
        print(check.__name__, "FAILED", type(error).__name__, error)
        failed = True
if failed:
    sys.exit(1)
