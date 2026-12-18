#!/usr/bin/env python3
"""Tabulate benchmark results, or compare two runs prompt by prompt.

    python3 evals/local/compare.py                  # every result in evals/local/results
    python3 evals/local/compare.py old.json new.json
"""
import hashlib, json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sign_test(a_only, b_only):
    """Two-sided exact McNemar test on the prompts that only one of the two runs got right."""
    n = a_only + b_only
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a_only, b_only) + 1)) / 2**n)


def table():
    print("| Computer | Run | Exact | Too low | Too high | Median ms | p95 ms | RAM MB | GPU MB |")
    print("|---|---|---|---|---|---|---|---|---|")
    for path in sorted((HERE / "results").glob("*/*.json")):
        r = json.loads(path.read_text())
        gpu = r.get("gpu_dedicated_mb", 0) + r.get("gpu_shared_mb", 0) if "gpu_dedicated_mb" in r else "?"
        print(f"| {path.parent.name} | {r['name']} | {r['exact']}/{r['n']} | {r['too_low']}/{r['hard_or_extreme']} "
              f"| {r['too_high']} | {r['median_ms']} | {r['p95_ms']} | {r.get('ram_mb', '?')} | {gpu} |")


def pair(first, second):
    a, b = (json.loads(Path(p).read_text()) for p in (first, second))
    source = (HERE.parent / "holdout.json").read_text(encoding="utf-8")
    data = json.loads(source)
    digest = hashlib.sha256(source.encode()).hexdigest()
    labels = [item["tier"] for item in data]
    for run in (a, b):
        if run["n"] != len(data) or [row[1] for row in run["rows"]] != labels:
            sys.exit("Run length or labels differ from holdout.json.")
        if "holdout_sha256" not in run:
            print(f"{run['name']} has no holdout checksum. Only the labels and row count could be checked.",
                  file=sys.stderr)
        elif run["holdout_sha256"] != digest:
            sys.exit("This run used a different version of holdout.json.")
    ok = [(x[0] == x[1], y[0] == y[1]) for x, y in zip(a["rows"], b["rows"])]
    a_only, b_only = sum(x and not y for x, y in ok), sum(y and not x for x, y in ok)
    print(f"A {a['name']}: {a['exact']}/{a['n']}   B {b['name']}: {b['exact']}/{b['n']}")
    print(f"only A right: {a_only}   only B right: {b_only}   p = {sign_test(a_only, b_only):.3f}")
    for item, x, y, (right_a, right_b) in zip(data, a["rows"], b["rows"], ok):
        if right_a != right_b:
            print(f"  [{item['tier']}] A={x[0]} B={y[0]}: {item['prompt'][:90]!r}")


if __name__ == "__main__":
    pair(*sys.argv[1:3]) if len(sys.argv) == 3 else table()
