#!/usr/bin/env python3
"""Check the router against public coding-agent tasks. Downloads them to evals/external/ on first use.

Each set orders tasks by difficulty. The score is AUC: the chance that a harder task gets a
higher tier than an easier one (0.50 is a coin flip). Prompt length is scored the same way
as a baseline.
"""
import csv, hashlib, json, random, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
import engine, t3route

t3route.EMBED_TIMEOUT = 300
T = t3route.TIERS
HF = "https://huggingface.co/"
csv.field_size_limit(10**9)


def get(url, name):
    target = HERE / "external" / name
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=60) as response:
            target.write_bytes(response.read())
    return target.read_text(encoding="utf-8")


CACHE = HERE / "external" / "tiers.json"
model = b"".join((HERE.parent / "harness/skill/t3-router" / f).read_bytes()
                 for f in ("t3route.py", "engine.py", "routes.json", "examples.json", "hybrid.json", "costs.json"))
MODEL_ID = hashlib.sha256(model + engine.model_size().encode()).hexdigest()[:12]
cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}


def tier_of(prompt):
    """Routing a long issue text takes seconds, so keep results for this router version."""
    key = MODEL_ID + hashlib.sha256(prompt.encode()).hexdigest()
    if key not in cache:
        cache[key] = t3route.decide(prompt, strict=True)["tier"]
        with engine.atomic_output(CACHE) as temp:
            temp.write_text(json.dumps(cache))
    return cache[key]


def auc(pairs):
    """pairs: (score, difficulty). Ties in score count half."""
    wins = total = 0
    for a, da in pairs:
        for b, db in pairs:
            if da > db:
                total += 1
                wins += 1 if a > b else 0.5 if a == b else 0
    return wins / total


def report(title, items, names):
    """items: (prompt, difficulty index into names)."""
    tiers = [T.index(tier_of(p)) for p, _ in items]
    levels = [d for _, d in items]
    print(f"\n{title}  n={len(items)}")
    print(f"  AUC router {auc(list(zip(tiers, levels))):.2f}, length {auc([(len(p), d) for p, d in items]):.2f}")
    for i, name in enumerate(names):
        part = [t for t, d in zip(tiers, levels) if d == i]
        print(f"  {name:18} n={len(part):3} " + " ".join(f"{t}={part.count(k)}" for k, t in enumerate(T)))


def swebench():
    """SWE-bench Verified (MIT). Difficulty is human annotators' estimated fix time."""
    names = ["<15 min fix", "15 min - 1 hour", "1-4 hours", ">4 hours"]
    items = []
    for offset in range(0, 500, 100):
        page = json.loads(get("https://datasets-server.huggingface.co/rows?dataset=princeton-nlp/SWE-bench_Verified"
                              f"&config=default&split=test&offset={offset}&length=100", f"swebench-{offset}.json"))
        items += [(r["row"]["problem_statement"], names.index(r["row"]["difficulty"])) for r in page["rows"]]
    rng = random.Random(7)
    sample = []
    for level in range(len(names)):
        part = [x for x in items if x[1] == level]
        sample += rng.sample(part, min(60, len(part)))
    report("SWE-bench Verified (up to 60 per level), human time estimate", sample, names)


def terminal_bench():
    """Terminal-Bench 2.1 (Apache-2.0). Difficulty set by task authors."""
    repo = "harborframework/terminal-bench-2.1"
    info = json.loads(get(f"{HF}api/datasets/{repo}", "tb-index.json"))
    names = ["easy", "medium", "hard"]
    items = []
    for f in sorted(x["rfilename"] for x in info["siblings"]):
        if f.startswith("tasks/") and f.endswith("/task.toml") and f.count("/") == 2:
            task = f.split("/")[1]
            meta = get(f"{HF}datasets/{repo}/resolve/main/{f}", f"tb/{task}.toml")
            level = next(line.split('"')[1] for line in meta.splitlines() if line.startswith("difficulty"))
            text = get(f"{HF}datasets/{repo}/resolve/main/tasks/{task}/instruction.md", f"tb/{task}.md")
            items.append((text, names.index(level)))
    report("Terminal-Bench 2.1, author difficulty", items, names)


def code_router_bench():
    """CodeRouterBench OOD set (MIT). Difficulty is how many of 8 models actually failed."""
    base = f"{HF}datasets/Lance1573/CodeRouterBench/resolve/main/"
    tasks = [json.loads(x) for x in get(base + "ood176_tasks.jsonl", "crb-tasks.jsonl").splitlines()]
    results = {}
    for r in csv.DictReader(get(base + "ood176_results_long.csv", "crb-results.csv").splitlines()):
        results.setdefault(r["task_id"], {})[r["model"]] = r["resolved"] == "1"
    failed = [(t["prompt"], 8 - sum(results[t["task_id"]].values())) for t in tasks]
    names = ["most solve (0-2 fail)", "split (3-5 fail)", "most fail (6-8 fail)"]
    report("CodeRouterBench, measured outcomes", [(p, min(n // 3, 2)) for p, n in failed], names)
    pairs = [(tier_of(t["prompt"]), results[t["task_id"]]) for t in tasks]
    need = [tier for tier, r in pairs if r.get("claude-opus-4-6") and not r.get("claude-sonnet-4-6")]
    easy = [tier for tier, r in pairs if r.get("claude-sonnet-4-6")]
    print(f"  only Opus solved it: sent to hard or extreme {sum(T.index(t) >= 2 for t in need)}/{len(need)}")
    print(f"  Sonnet solved it:    sent to hard or extreme {sum(T.index(t) >= 2 for t in easy)}/{len(easy)}")


failed = False
for check in (swebench, terminal_bench, code_router_bench):
    try:
        check()
    except Exception as error:
        print(check.__name__, "FAILED", type(error).__name__, error)
        failed = True
if failed:
    sys.exit(1)
