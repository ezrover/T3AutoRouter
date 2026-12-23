"""Compare model substitution and effort changes on identical tasks."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import urllib.request
from collections import Counter

HERE = Path(__file__).resolve().parent
SOURCES = {
    "routes.csv": ("lm-sys/RouteLLM/0b64fdafe049e596a3f5657c219329f24af24198/routellm/evals/gsm8k/gsm8k_responses.csv",
                   "1f38ed03db354a020f71e92022383dc3cf37bbf2694dea4daaeea7b6c43fe57b"),
    "switch.json": ("NVIDIA-NeMo/Switchyard/298889963e29d8324c69d220c4b8da6513bcff4d/benchmark/deepswe-v11-composite-results.json",
                    "c0278c4db0cb590a349dcfeba7f867073650b295fad7e921a9af0cfd795bc888"),
}


def fetch(folder, name):
    source, sha = SOURCES[name]
    path = folder / name
    if path.exists():
        data = path.read_bytes()
    else:
        with urllib.request.urlopen("https://raw.githubusercontent.com/" + source, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("unexpected benchmark digest for " + name)
    folder.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data.decode()


def paired(rows, a, b):
    pairs = Counter((r[a], r[b]) for r in rows if a in r and b in r)
    return dict(n=sum(pairs.values()), both=pairs[True, True], rescued=pairs[False, True],
                lost=pairs[True, False], neither=pairs[False, False])


def external(folder):
    reader = csv.DictReader(io.StringIO(fetch(folder, "routes.csv")))
    a, b = reader.fieldnames[1:3]
    rows = [{k: {"True": True, "False": False}[r[k]] for k in (a,b)} for r in reader]
    print(a, b, paired(rows, a, b))
    study = json.loads(fetch(folder, "switch.json"))
    for campaign in study["campaigns"]:
        runs = campaign["runs"]
        if any(r["tasks"] != study["tasks_per_repeat"] for r in runs) or len(runs) != campaign["repeats"]:
            raise ValueError("missing repeat or task")
        print(campaign["name"], sum(r["passed"] for r in runs), "/", sum(r["tasks"] for r in runs),
              "tasks with priced usage", sum(r["tasks_with_priced_usage"] for r in runs))


def outcomes():
    excluded = json.loads((HERE / "excluded.json").read_text())
    tasks = {}
    for line in (HERE / "results.jsonl").read_text().splitlines():
        r = json.loads(line)
        if not r["infra"] and r["task"] not in excluded:
            tasks.setdefault(r["task"], {})[r["config"]] = r["pass"]
    return tasks


def local():
    tasks = outcomes()
    for model in ("sonnet", "astra", "opus", "gemini", "fable"):
        for other in (model+"-high", "sonnet-medium", "astra-medium", "gemini-medium"):
            if other != model+"-medium":
                print(model+"-medium", other, paired(tasks.values(), model+"-medium", other))


if __name__ == "__main__":
    local()
    if len(sys.argv) > 1:
        external(Path(sys.argv[1]))
