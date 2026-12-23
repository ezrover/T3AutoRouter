"""An explicit swarm: parts you delimit, each routed on its own, run in its own project copy, accepted only by checks.

  t3-router --router-swarm swarm.json          print the plan and its cost; start nothing
  t3-router --router-swarm swarm.json --run    start the members, check, assemble, report

Run it from a terminal. The router chat cannot: its hook ends at once, and a swarm has to outlive it to check the result.
The router never splits a prompt for you (the chat runs no model); you name the parts, the paths each owns and the command
that checks each. Nothing is written to your project: the assembled tree goes to a new folder and you copy it over.

{"project": ".", "intent": "shared goal; a risk word here floors every member", "budget": 6,
 "parts": [{"id": "money", "prompt": "...", "owns": ["money.py"], "check": "python -m pytest -q test_money.py",
            "model": "haiku", "effort": "low"}],          # model and effort are optional: the router picks
 "check": "python -m pytest -q"}                          # optional, run on the assembled tree

Opt-in and unproven: independent studies find multi-agent coding costs 1.4 to 7 times more for the same pass rate (SPECS R16).
"""
import concurrent.futures, hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile, time
from pathlib import Path, PurePosixPath

import engine, t3route

MAX_MEMBERS = 6
MAX_PARALLEL = 3
TIMEOUT_S = 1500
DEVICES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
IGNORE = (".git", "__pycache__", ".pytest_cache", "node_modules", ".venv")


def clash(a, b):
    a, b = a.strip("/"), b.strip("/")
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def plan(manifest):
    """Validate the manifest and route each part on its own. A risk word in the intent or any part floors every member."""
    parts = manifest.get("parts") or []
    if not 1 <= len(parts) <= MAX_MEMBERS:
        raise ValueError(f"a swarm has 1 to {MAX_MEMBERS} parts")
    seen = []
    for part in parts:
        for key in ("id", "prompt", "check"):
            if not isinstance(part.get(key), str) or not part[key].strip():
                raise ValueError(f"every part needs a non-empty {key}")
        if not re.fullmatch(r"[\w.-]*\w", part["id"]) or part["id"].lower() == "out" \
                or part["id"].lower().split(".")[0] in DEVICES:
            raise ValueError(f"part id {part['id']!r} must be a plain name of letters, digits, _ . - and not 'out'")
        for key in ("model", "effort"):
            if key in part and not isinstance(part[key], str):
                raise ValueError(f"part {part['id']} {key} must be text")
        if part.get("effort") and not part.get("model"):
            raise ValueError(f"part {part['id']} sets an effort without a model")
        if part.get("model") and part["model"] not in t3route.ROUTES["aliases"]:
            raise ValueError(f"part {part['id']} names unknown model {part['model']!r}")
        if part.get("effort") and part["effort"] not in t3route.EFFORTS:
            raise ValueError(f"part {part['id']} names unknown effort {part['effort']!r}")
        owns = part.get("owns")
        if not isinstance(owns, list) or not owns or not all(isinstance(p, str) and p.strip() for p in owns):
            raise ValueError(f"part {part['id']} must own at least one path")
        owns = part["owns"] = [PurePosixPath(o.replace("\\", "/")).as_posix() for o in owns]
        for path in owns:
            if Path(path).is_absolute() or ".." in Path(path).parts:
                raise ValueError(f"part {part['id']} owns {path!r}: owned paths are relative and stay inside the project")
        if part["id"].lower() in [p["id"].lower() for p in seen]:
            raise ValueError(f"duplicate part id {part['id']}")
        for other in seen:
            if any(clash(a, b) for a in owns for b in other["owns"]):
                raise ValueError(f"parts {other['id']} and {part['id']} own overlapping paths")
        seen.append(part)
    risk = re.search(t3route.ROUTES["risk"], " ".join([manifest.get("intent", "")] + [p["prompt"] for p in parts]), re.I)
    members = []
    for part in parts:
        text = part["prompt"].strip()
        if part.get("model"):
            text = f"!{part['model']} {part.get('effort', '')} {text}".replace("  ", " ")
        decision = t3route._decide(text, False, {})
        if risk and "override" not in decision["reason"] and decision.get("tier") not in ("hard", "extreme"):
            model, effort, _ = t3route.choose("hard", risky=True)
            decision = {**decision, "tier": "hard", "model": model, "effort": effort,
                        "reason": f'risk word "{risk.group(0)}" in the swarm sets the minimum to hard'}
        scope = ("Work only in this folder and edit only these paths: " + ", ".join(part["owns"]) +
                 ". Do not change tests or any other file. Do not ask questions.")
        members.append({"id": part["id"], "owns": part["owns"], "check": part["check"], "model": decision["model"],
                        "effort": decision["effort"], "tier": decision.get("tier", "override"), "reason": decision["reason"],
                        "decision": decision, "message": "\n\n".join(x for x in (manifest.get("intent"), decision["prompt"], scope) if x)})
    return members


def estimate(members):
    """Expected cost in sonnet-medium runs from costs.json, and how many members it could not price."""
    try:
        rows = json.loads(t3route.COSTS_FILE.read_bytes())["tiers"]
    except (OSError, ValueError, KeyError):
        rows = {}
    price = {(r["model"], r["effort"]): r["expected"] for tier in rows.values() for r in tier}
    known = [price[m["model"], m["effort"]] for m in members if (m["model"], m["effort"]) in price]
    return {"threads": len(members), "expected_runs": round(sum(known), 2), "unpriced": len(members) - len(known)}


def snapshot(folder):
    out = {}
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in IGNORE]
        for name in files:
            path = Path(base) / name
            out[path.relative_to(folder).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def owned(path, owns):
    return any(path == o.strip("/") or path.startswith(o.strip("/") + "/") for o in owns)


def launch_member(member, folder, timeout):
    """Start one member's thread in its project copy and wait. The thread id is not kept: it is private to this machine."""
    t3 = t3route.t3_command()
    subprocess.run([t3, "project", "add", "--title", f"swarm-{member['id']}", str(folder)], capture_output=True, text=True)
    command = [t3, "thread", "start", "--wait", "--json", *t3route.thread_args(member["decision"]), str(folder), "-"]
    try:
        r = subprocess.run(command, input=member["message"], capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        return {"exit": r.returncode}
    except subprocess.TimeoutExpired:
        return {"exit": -9, "timeout": True}
    finally:
        subprocess.run([t3, "project", "remove", "--force", str(folder)], capture_output=True, text=True)


def command_ok(command, folder, timeout=300):
    try:
        r = subprocess.run(shlex.split(command), cwd=folder, capture_output=True, text=True, timeout=timeout)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        return False, f"{type(error).__name__}: {error}"
    return r.returncode == 0, (r.stdout + r.stderr).strip()[-300:]


def run(manifest, launcher=launch_member, work=None):
    members = plan(manifest)
    cost = estimate(members)
    if manifest.get("budget") is not None and cost["unpriced"]:
        raise ValueError(f"{cost['unpriced']} member(s) have no price, so the budget cannot be checked")
    if manifest.get("budget") is not None and cost["expected_runs"] > manifest["budget"]:
        raise ValueError(f"expected cost {cost['expected_runs']} sonnet-medium runs is over the budget {manifest['budget']}")
    project = Path(manifest["project"]).resolve()
    work = Path(work or tempfile.mkdtemp(prefix="swarm-", dir=_cache()))
    parallel = max(1, min(manifest.get("max_parallel", MAX_PARALLEL), len(members)))
    base, deadline = snapshot(project), time.time() + manifest.get("timeout_s", TIMEOUT_S) * -(-len(members) // parallel)
    report = {"cost": cost, "members": [], "gate": [], "status": "fail", "out": str(work / "out")}

    def work_one(m):
        folder = work / m["id"]
        shutil.copytree(project, folder, ignore=shutil.ignore_patterns(*IGNORE))
        if time.time() > deadline:
            return {"id": m["id"], "status": "skipped"}
        started = time.time()
        result = launcher(m, folder, manifest.get("timeout_s", TIMEOUT_S))
        after = snapshot(folder)
        changed = sorted(p for p in set(base) | set(after) if base.get(p) != after.get(p))
        outside = [p for p in changed if not owned(p, m["owns"])]
        status = "scope" if outside else ("failed" if result.get("exit") else "done")
        return {"id": m["id"], "model": m["model"], "effort": m["effort"], "status": status, "seconds": round(time.time() - started),
                "changed": changed, "outside": outside}

    with concurrent.futures.ThreadPoolExecutor(parallel) as pool:
        report["members"] = list(pool.map(work_one, members))
    out = work / "out"
    shutil.copytree(project, out, ignore=shutil.ignore_patterns(*IGNORE))
    for m, r in zip(members, report["members"]):
        if r["status"] == "done":
            for path in r["changed"]:
                src, dst = work / m["id"] / path, out / path
                if src.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                elif dst.exists():
                    dst.unlink()
    if all(r["status"] == "done" for r in report["members"]):
        checks = [(m["id"], m["check"]) for m in members] + ([("integration", manifest["check"])] if manifest.get("check") else [])
        report["gate"] = [{"id": i, "pass": ok, "tail": tail} for i, c in checks for ok, tail in [command_ok(c, out)]]
        report["status"] = "pass" if all(g["pass"] for g in report["gate"]) else "fail"
    for m in members:
        shutil.rmtree(work / m["id"], ignore_errors=True)  # keep only the assembled tree
    report["project_untouched"] = snapshot(project) == base
    if not report["project_untouched"]:
        report["status"] = "fail"
    t3route.event("swarm", status=report["status"], members=[{k: r.get(k) for k in ("id", "model", "effort", "status")}
                                                             for r in report["members"]], gate=[g["pass"] for g in report["gate"]])
    return report


def _cache():
    folder = engine.CACHE / "swarm"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def main(path, start):
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    members = plan(manifest)
    cost = estimate(members)
    for m in members:
        print(f"{m['id']:14} {m['model']} {m['effort']} ({m['tier']}): {m['reason']}")
    print(f"{cost['threads']} threads, about {cost['expected_runs']} sonnet-medium runs expected"
          + (f", {cost['unpriced']} unpriced" if cost["unpriced"] else "")
          + "; each thread adds about 53,000 tokens of cache write.")
    if not start:
        print("Nothing started. Add --run to start it.")
        return 0
    report = run(manifest)
    for r in report["members"]:
        print(f"{r['id']:14} {r['status']}" + (f", touched outside its paths: {', '.join(r['outside'])}" if r.get("outside") else ""))
    for g in report["gate"]:
        print(f"check {g['id']:14} {'pass' if g['pass'] else 'FAIL'}")
    print(f"{report['status'].upper()}. Assembled tree: {report['out']}" + ("" if report["project_untouched"] else "  (your project changed while the swarm ran)"))
    return 0 if report["status"] == "pass" else 1
