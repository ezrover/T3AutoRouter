#!/usr/bin/env python3
"""Build a standalone agent harness (a Python zipapp). See ../SKILL.md."""
import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

SKIP = {"__pycache__", ".pytest_cache", ".git", ".DS_Store"}


def walk(folder):
    """Every file below folder, following linked folders but never a link back to a parent."""
    for top, dirs, names in os.walk(folder, followlinks=True):
        here = Path(top)
        above = {here.resolve(), *here.resolve().parents}
        dirs[:] = sorted(d for d in dirs if d not in SKIP
                         and not ((here / d).is_symlink() and (here / d).resolve() in above))
        for name in sorted(names):
            if name in SKIP:
                continue
            if not (here / name).is_file():
                sys.exit(f"broken link or special file: {here / name}")
            yield here / name


def tree(folder, prefix):
    for path in walk(folder):
        yield f"{prefix}/{path.relative_to(folder).as_posix()}", path.read_bytes(), path.stat().st_mode & 0o777


def markdown(source):
    if source.is_dir():
        return [p for p in walk(source) if p.suffix == ".md"]
    if not source.is_file():
        sys.exit(f"not found: {source}")
    return [source]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", required=True, choices=["claude", "codex", "pi"])
    parser.add_argument("--name", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--agents-md", type=Path)
    parser.add_argument("--rules", type=Path, action="append", default=[])
    parser.add_argument("--skill", type=Path, action="append", default=[])
    parser.add_argument("--hooks", type=Path, help="folder with hooks.json; for pi, extension .ts/.js files")
    parser.add_argument("--subagent", type=Path, action="append", default=[],
                        help="agent definition .md (claude only)")
    parser.add_argument("--lib", type=Path, help="shared code for hooks and skills, at $HARNESS_ROOT/lib")
    parser.add_argument("--model", help="default session model")
    parser.add_argument("--effort", help="default session effort")
    parser.add_argument("--agent-arg", action="append", default=[],
                        help="default argument for the agent, written --agent-arg=VALUE")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.name):
        parser.error("--name takes lowercase letters, digits and hyphens")

    files = [("bundle/plugin/.claude-plugin/plugin.json",
              json.dumps({"name": args.name}).encode(), 0o644)]
    names = set()
    for skill in args.skill:
        skill = skill.resolve()
        if not (skill / "SKILL.md").is_file():
            parser.error(f"no SKILL.md in {skill}")
        if skill.name in names:
            parser.error(f"two skills are named {skill.name}")
        names.add(skill.name)
        files += tree(skill, f"bundle/plugin/skills/{skill.name}")
    if args.hooks:
        if args.agent == "pi":
            if not [p for p in args.hooks.glob("*.[jt]s")]:
                parser.error(f"no .ts or .js extension in {args.hooks}")
        elif not (args.hooks / "hooks.json").is_file():
            parser.error(f"no hooks.json in {args.hooks}")
        else:
            json.loads((args.hooks / "hooks.json").read_text(encoding="utf-8"))
        files += tree(args.hooks.resolve(), "bundle/plugin/hooks")
    if args.lib:
        if not args.lib.is_dir():
            parser.error(f"not a folder: {args.lib}")
        files += tree(args.lib.resolve(), "bundle/lib")
    if args.subagent and args.agent != "claude":
        parser.error("--subagent works with --agent claude only")
    agents = set()
    for sub in args.subagent:
        if sub.name in agents:
            parser.error(f"two subagent files are named {sub.name}")
        agents.add(sub.name)
        files.append((f"bundle/plugin/agents/{sub.name}", sub.read_bytes(), 0o644))
    sources = ([args.agents_md] if args.agents_md else []) + args.rules
    text = "\n\n".join(p.read_text(encoding="utf-8") for s in sources for p in markdown(s))
    if text:
        name = "CLAUDE.md" if args.agent == "claude" else "AGENTS.md"
        files.append((f"bundle/context/{name}", text.encode(), 0o444))

    digest = hashlib.sha256()
    for name, data, mode in files:
        digest.update(f"{name}\0{len(data)}\0{mode}\0".encode() + data)
    meta = {"name": args.name, "agent": args.agent, "digest": digest.hexdigest()[:16]}
    meta.update({k: v for k, v in (("model", args.model), ("effort", args.effort),
                                   ("args", args.agent_arg)) if v})
    files += [("meta.json", json.dumps(meta).encode(), 0o644),
              ("__main__.py", (Path(__file__).parent / "launcher.py").read_bytes(), 0o644)]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("wb") as out:
        out.write(b"#!/usr/bin/env python3\n")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data, mode in files:
                info = zipfile.ZipInfo(name)
                info.external_attr = mode << 16
                z.writestr(info, data, zipfile.ZIP_DEFLATED)
    args.out.chmod(0o755)
    print(f"built {args.out} ({args.agent}, {len(names)} skills)")


if __name__ == "__main__":
    main()
