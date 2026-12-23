#!/usr/bin/env python3
"""Check outcome tasks: the starter must fail the hidden tests and the reference solution must pass them.

  python3 check_tasks.py [task-prefix ...]     for example: g f
Also checks that each task is in a manifest and that its prompt does not mention the hidden test file.
"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS = HERE / "tasks"


def pytest(folder):
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "_hidden_test.py"],
                       cwd=folder, capture_output=True, text=True, timeout=120)
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
    return r.returncode, tail


def main():
    prefixes = sys.argv[1:] or [""]
    tiers = {}
    for m in TASKS.glob("manifest_*.json"):
        tiers.update(json.loads(m.read_text()))
    bad = 0
    for task in sorted(p for p in TASKS.iterdir() if p.is_dir() and any(p.name.startswith(x) for x in prefixes)):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            shutil.copytree(task / "files", work, dirs_exist_ok=True)
            shutil.copy(task / "hidden_test.py", work / "_hidden_test.py")
            start = pytest(work)
            shutil.copytree(task / "ref", work, dirs_exist_ok=True)
            ref = pytest(work)
        problems = []
        if start[0] == 0: problems.append("starter passes the hidden tests")
        if ref[0] != 0: problems.append("reference fails")
        if task.name not in tiers: problems.append("not in a manifest")
        if "hidden_test" in (task / "prompt.md").read_text(encoding="utf-8"): problems.append("prompt mentions the hidden test")
        bad += bool(problems)
        print(f"{task.name:28} {tiers.get(task.name, '?'):8} starter: {start[1]:40} ref: {ref[1]:30} {'; '.join(problems) or 'ok'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
