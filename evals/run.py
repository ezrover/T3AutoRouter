#!/usr/bin/env python3
"""Score the router on a JSON list of {"prompt", "tier"} (default: holdout.json)."""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
import t3route

T = t3route.TIERS
data = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "holdout.json").read_bytes())
if not isinstance(data, list) or not data:
    sys.exit("Supply a nonempty JSON list of prompts and tiers.")
training = json.loads((t3route.HERE / "examples.json").read_bytes())
seen = {p for prompts in training.values() for p in prompts}
rows = []
for i, item in enumerate(data, 1):
    if not isinstance(item, dict) or item.get("tier") not in T or not isinstance(item.get("prompt"), str):
        sys.exit(f"Prompt {i} needs a string prompt and a valid tier.")
    try:
        decision = t3route.decide(item["prompt"], strict=True)
    except Exception as error:
        sys.exit(f"Cannot score prompt {i} ({type(error).__name__}: {error})")
    if "tier" not in decision:
        sys.exit(f"Prompt {i} needs a valid tier and a task without a model override.")
    rows.append((decision["tier"], item["tier"]))
big = [(g, t) for g, t in rows if t in T[2:]]
print(f"exact {sum(g == t for g, t in rows)}/{len(rows)}")
unseen = [g == t for item, (g, t) in zip(data, rows) if t3route.strip_notice(item["prompt"]) not in seen]
if len(unseen) != len(rows):
    print(f"exact excluding training prompts {sum(unseen)}/{len(unseen)}" if unseen else "All prompts appear in training.")
if big:
    print(f"too low on hard or extreme {sum(T.index(g) < T.index(t) for g, t in big)}/{len(big)}")
print(f"too high {sum(T.index(g) > T.index(t) for g, t in rows)}/{len(rows)}")
for tier in T:
    print(f"  {tier:9} {sum(g == t for g, t in rows if t == tier)}/{sum(t == tier for _, t in rows)}")
