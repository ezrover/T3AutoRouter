#!/usr/bin/env python3
"""Score the swarm gate on the decomposable tasks: it must accept the reference and reject every one-module-reverted variant.

  python3 evals/outcomes/swarm_gate.py [task-prefix ...]     default: g (the six decomposable tasks)

For each task the starter files plus the hidden test form the project, each module is a part with its own check
(`pytest -k partN`) and the whole test is the integration check. No model runs: the members are scripted copies of
`ref/`, so this measures the gate alone. Known-bad cases are free: revert one module to its starter.
A false accept (a broken tree passed) or a false reject (the reference refused) is a gate defect.
"""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
import swarm, t3route


def parts_of(task):
    """module file -> pytest part keyword, from the hidden test names (test_part1_* ...)."""
    text = (task / "hidden_test.py").read_text(encoding="utf-8")
    found = sorted({int(n) for n in re.findall(r"def test_part(\d+)_", text)})
    modules = sorted(p.name for p in (task / "ref").glob("*.py"))
    return dict(zip(modules, [f"part{n}" for n in found])) if len(modules) == len(found) else None


def score(task):
    """Return (cases, false_accepts, false_rejects) for one task, or None when its parts do not map onto its modules."""
    mapping = parts_of(task)
    if not mapping:
        return None
    py = swarm.shlex.quote(Path(sys.executable).as_posix())
    pytest = f"{py} -m pytest -q -p no:cacheprovider hidden_test.py"
    project = Path(tempfile.mkdtemp(prefix="swarm-gate-"))
    try:
        shutil.copytree(task / "files", project, dirs_exist_ok=True)
        shutil.copy(task / "hidden_test.py", project / "hidden_test.py")
        manifest = {"project": str(project), "check": pytest, "parts": [
            {"id": m, "prompt": f"fix {m}", "owns": [m], "check": f"{pytest} -k {k}"} for m, k in mapping.items()]}

        def launcher(broken):
            def go(member, folder, timeout):
                if member["id"] != broken:
                    shutil.copy(task / "ref" / member["id"], Path(folder) / member["id"])
                return {"exit": 0}
            return go
        with patch.object(t3route, "classify", return_value=("standard", ["x"])), patch.object(t3route, "CACHE", Path(tempfile.mkdtemp())), \
                patch.object(t3route, "model_available", lambda model: (True, "")):
            good = swarm.run(manifest, launcher(None))["status"] == "pass"
            bad = [swarm.run(manifest, launcher(m))["status"] == "pass" for m in mapping]
        return 1 + len(bad), sum(bad), 0 if good else 1
    finally:
        shutil.rmtree(project, ignore_errors=True)


def main(prefixes):
    total = [0, 0, 0]
    for task in sorted(p for p in (HERE / "tasks").iterdir() if p.is_dir() and any(p.name.startswith(x) for x in prefixes)):
        result = score(task)
        if result:
            print(f"{task.name:24} cases {result[0]:2}  false accepts {result[1]}  false rejects {result[2]}")
            total = [a + b for a, b in zip(total, result)]
    print(f"{'total':24} cases {total[0]:2}  false accepts {total[1]}  false rejects {total[2]}")
    return 1 if total[1] or total[2] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["g"]))
