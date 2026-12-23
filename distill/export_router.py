"""Refit the unedited hybrid on all paired public development tasks."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from repository_loop import choose

root = Path(__file__).resolve().parents[1]
work = Path(sys.argv[1])
reference = json.loads((root / "evals/results/routing/hybrid.json").read_bytes())
data = (work / "data/dataset.jsonl").read_bytes()
rows = list(map(json.loads, data.splitlines()))
with np.load(work / "qwen_capture.npz") as capture:
    if not (str(capture["sha"]) == hashlib.sha256(data).hexdigest() == reference["data_sha256"]
            and str(capture["revision"]) == reference["revision"]):
        raise ValueError("wrong Qwen capture or task data")
    vectors = capture["vectors"].astype(float)
names = sorted(rows[0]["passes"])
length = np.log1p([len(r["prompt"]) for r in rows])
x = np.column_stack((vectors, length))
y = np.array([[r["passes"][m] for m in names] for r in rows], float)
y -= y.mean(1, keepdims=True)
folds = np.array([r["fold"] for r in rows])
for k in range(5):
    train, test = folds != k, folds == k
    for i,j in zip(np.where(test)[0], choose(x[train], y[train], x[test])):
        if reference["history"][0]["choices"][rows[i]["id"]] != names[j]:
            raise ValueError("failed to reproduce hybrid predictions")
z = x - x.mean(0)
w = z.T @ np.linalg.solve(z @ z.T + .3*np.eye(len(rows)), y-y.mean(0))
head = dict(models=names, weights=w.T.tolist(), bias=(y.mean(0)-x.mean(0)@w).tolist(),
            revision=reference["revision"], data_sha256=reference["data_sha256"])
out = work / "hybrid.json"
out.write_text(json.dumps(head, separators=(",", ":"))+"\n")
print("Matched all fold predictions. Full-data head:", hashlib.sha256(out.read_bytes()).hexdigest())
