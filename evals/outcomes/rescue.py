#!/usr/bin/env python3
"""Does escalating to a stronger setting help? Count rescues and harms per pair.

A rescue is a task the first setting failed and the second passed. A harm is the
reverse. Escalation (a cascade, or a higher tier) pays only where rescues beat
harms by more than its extra cost. Usage: rescue.py [from:to ...]
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAIRS = ["haiku-low:sonnet-medium", "sonnet-medium:opus-medium", "sonnet-medium:fable-high",
         "sonnet-medium:sonnet-high", "opus-medium:opus-high"]
skip = set(json.loads((HERE / "excluded.json").read_text()))
ok = {}
for line in (HERE / "results.jsonl").read_text().splitlines():
    r = json.loads(line)
    if not r["infra"] and r["task"] not in skip:
        ok[(r["task"], r["config"])] = r["pass"]
for pair in sys.argv[1:] or PAIRS:
    a, b = pair.split(":")
    both = sorted({t for t, c in ok if c == a} & {t for t, c in ok if c == b})
    rescue = [t for t in both if not ok[t, a] and ok[t, b]]
    harm = [t for t in both if ok[t, a] and not ok[t, b]]
    print(f"{a} -> {b}: n={len(both)} rescue={len(rescue)} {rescue} harm={len(harm)} {harm}")
