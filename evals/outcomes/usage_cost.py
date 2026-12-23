#!/usr/bin/env python3
"""Token cost of grid runs, read from the Claude transcripts each run leaves behind.

  python3 usage_cost.py [label ...]      write usage.jsonl rows for every run of those labels (default: all found)

Claude runs read ~/.claude/projects; Codex runs (Astra, Sol) read ~/.codex/sessions, where each rollout
records the run folder as its cwd and a running total_token_usage. Antigravity (Gemini) logs hold no token
counts, so Gemini cannot be priced from tokens.

A run's folder is `t3-outcomes-runs-<task>--<label>` under ~/.claude/projects. Planner and subagent
messages all sit under it. Dollars use `prices.json` list prices; cache reads and writes use each
model's factors below. Only Claude runs leave transcripts, so Codex and Antigravity settings keep the
seconds proxy in costs.py.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRICES = json.loads((HERE / "prices.json").read_text())["models"]
# cache read and 5-minute cache write, as multiples of the input price (OpenRouter list prices, 2026-12-18)
CACHE = {"claude-haiku-5-5": (0.1, 1.25), "claude-sonnet-5-5": (0.05, 1.25), "claude-sonnet-5-6": (0.05, 1.25),
         "claude-opus-5-5": (0.05, 1.25), "claude-opus-5-6": (0.05, 1.25), "claude-fable-5-2": (0.025, 1.25)}
ROOT = Path.home() / ".claude/projects"
CODEX = Path.home() / ".codex/sessions"
CODEX_READ = 0.05  # cached input as a multiple of the input price (OpenRouter: 0.4 on 8, 0.1 on 2)


def usd(model, u):
    price, (read, write) = PRICES[model], CACHE[model]
    return (u["in"] * price["in"] + u["out"] * price["out"] + u["read"] * price["in"] * read
            + u["write"] * price["in"] * write) / 1e6


def run_cost(folder):
    seen, by_model = set(), {}
    sessions = sorted(folder.glob("*.jsonl"), key=lambda f: f.stat().st_mtime)
    if not sessions:
        return {"usd": 0.0, "models": {}}
    last = sessions[-1]  # a rerun of the same task leaves older sessions here; only the newest was graded
    for f in [last] + list((folder / last.stem).rglob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = (json.loads(line).get("message") or {})
            u, key = m.get("usage"), (m.get("id"), m.get("model"))
            if not u or m.get("role") != "assistant" or key in seen or m.get("model") not in CACHE:
                continue
            seen.add(key)
            t = by_model.setdefault(m["model"], dict(msgs=0, **{k: 0 for k in ("in", "out", "read", "write")}))
            t["msgs"] += 1; t["in"] += u.get("input_tokens", 0); t["out"] += u.get("output_tokens", 0)
            t["read"] += u.get("cache_read_input_tokens", 0); t["write"] += u.get("cache_creation_input_tokens", 0)
    return {"usd": round(sum(usd(m, t) for m, t in by_model.items()), 4), "models": by_model}


def codex_run(path):
    """(run folder, model, total usage) of one Codex rollout, or None when it is not a grid run."""
    cwd = model = usage = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if "turn_context" not in line and "token_count" not in line:
            continue
        r = json.loads(line)
        p = r.get("payload") or {}
        if r.get("type") == "turn_context":
            cwd, model = p.get("cwd"), p.get("model")
        elif p.get("type") == "token_count" and p.get("info"):
            usage = p["info"]["total_token_usage"]
    m = re.search(r"t3-outcomes[\\/]runs[\\/](.+?)__(.+)$", cwd or "")
    return (m.group(1), m.group(2), model, usage) if m and usage else None


def codex_usd(model, u):
    """Output includes reasoning tokens; cached input is billed at the read rate, the rest at the input rate."""
    price = PRICES[model]
    fresh = u["input_tokens"] - u["cached_input_tokens"]
    return (fresh * price["in"] + u["cached_input_tokens"] * price["in"] * CODEX_READ + u["output_tokens"] * price["out"]) / 1e6


def codex_rows(labels):
    newest = {}
    for f in sorted(CODEX.rglob("rollout-*.jsonl"), key=lambda f: f.stat().st_mtime):
        if "t3-outcomes" not in f.read_text(encoding="utf-8", errors="ignore")[:200000]:
            continue
        run = codex_run(f)
        if run and (not labels or run[1] in labels) and run[2] in PRICES:
            newest[run[0], run[1]] = (run[2], run[3])  # a rerun of the same task: the newest rollout was graded
    return [{"task_dir": t.replace("_", "-"), "label": label, "usd": round(codex_usd(model, u), 4),
             "models": {model: {"msgs": 1, "in": u["input_tokens"] - u["cached_input_tokens"], "out": u["output_tokens"],
                                "read": u["cached_input_tokens"], "write": 0}}}
            for (t, label), (model, u) in newest.items()]


def main():
    labels = set(sys.argv[1:])
    rows = codex_rows(labels) if CODEX.exists() else []
    for folder in sorted(ROOT.glob("*t3-outcomes-runs-*--*")):
        m = re.search(r"t3-outcomes-runs-(.+?)--(.+)$", folder.name)
        task, label = m.group(1), m.group(2)
        if labels and label not in labels:
            continue
        rows.append({"task_dir": task, "label": label, **run_cost(folder)})
    (HERE / "usage.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    for r in rows:
        print(f"{r['label']:14} {r["task_dir"][:34]:34} ${r['usd']:.4f}")


if __name__ == "__main__":
    main()
