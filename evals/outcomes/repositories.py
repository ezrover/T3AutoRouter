"""Build paired CodeRouterBench development rows from digest-pinned MIT inputs."""
import csv
import hashlib
import io
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

MODELS = ("claude-sonnet-4-6", "claude-opus-4-6", "gpt-5.4")
BASE = "https://huggingface.co/datasets/Lance1573/CodeRouterBench/resolve/main/"


def source(cache, local, remote, digest):
    path = cache / local
    data = path.read_bytes() if path.exists() else urllib.request.urlopen(BASE + remote, timeout=60).read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("benchmark changed: " + remote)
    return data.decode()


def group(task):
    name = task["original_task_id"].lower()
    if task["bench"] == "longcli":
        return name.split("_")[0]
    return re.split(r"\.|-[0-9]+$|__(?=[a-f0-9]{6}__)", name)[0]


def paired(tasks, grades):
    cells = defaultdict(dict)
    for row in grades:
        m = row["model"]
        if m in MODELS and row["graded"] == "1":
            result = {"1": True, "0": False}[row["resolved"]]
            if m in cells[row["task_id"]]:
                raise ValueError("duplicate grade")
            cells[row["task_id"]][m] = result
    rows = []
    for task in tasks:
        key = task["task_id"]
        if len(cells[key]) == len(MODELS):
            rows.append(dict(id=key, group=group(task), prompt=task["prompt"], passes=cells[key]))
    counts = Counter(r["group"] for r in rows)
    loads = [0]*5
    folds = {}
    for name, size in counts.most_common():
        folds[name] = loads.index(min(loads))
        loads[folds[name]] += size
    for row in rows:
        row["fold"] = folds[row["group"]]
    return rows


if __name__ == "__main__":
    cache = Path(__file__).resolve().parents[1] / "external"
    tasks = source(cache, "crb-tasks.jsonl", "ood176_tasks.jsonl",
                   "081712d8e4e6dc38b7fce3856b6586ea84b05487047ae4ab04d69bdb8ba03e41")
    grades = source(cache, "crb-results.csv", "ood176_results_long.csv",
                    "c91da8e2544d4eb3e56165cf5d3757da189fe1a944ec32e787cbfa48e15168bb")
    rows = paired(map(json.loads, tasks.splitlines()), csv.DictReader(io.StringIO(grades)))
    data = "".join(json.dumps(r, sort_keys=True)+"\n" for r in rows).encode()
    out = Path(sys.argv[1]) / "data"
    out.mkdir(exist_ok=True, parents=True)
    (out / "dataset.jsonl").write_bytes(data)
    print(hashlib.sha256(data).hexdigest(), len(rows), Counter(r["group"] for r in rows))
