#!/usr/bin/env python3
"""Run a built harness once and check what actually loaded. See ../SKILL.md."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

TOOL_EVENTS = {"PreToolUse", "PostToolUse", "PostToolUseFailure"}
# Events any one-shot prompt triggers; others need a situation this run may not create.
ALWAYS = {"SessionStart", "UserPromptSubmit", "Stop"}
HOOKS = "bundle/plugin/hooks/hooks.json"


def frontmatter_name(text, default):
    head = re.match(r"---\n(.*?)\n---", text, re.S)
    found = head and re.search(r"^name:\s*[\"']?([^\"'\n]+?)[\"']?\s*$", head[1], re.M)
    return found[1] if found else default


class Bundle:
    def __init__(self, path):
        with zipfile.ZipFile(path) as z:
            self.meta, names = json.loads(z.read("meta.json")), z.namelist()
            self.skills = [p.parts[3] for p in map(PurePosixPath, names)
                           if p.parts[:3] == ("bundle", "plugin", "skills") and p.parts[4:] == ("SKILL.md",)]
            self.agents = [frontmatter_name(z.read(n).decode(), PurePosixPath(n).stem)
                           for n in names if n.startswith("bundle/plugin/agents/")]
            self.hooks = json.loads(z.read(HOOKS)).get("hooks", {}) if HOOKS in names else {}
            self.text = next((z.read(n).decode() for n in names if n.startswith("bundle/context/")), "")


def bash_words(group):
    """Arguments that satisfy each hook's `if` filter, such as Bash(*youtube*); None if not derivable."""
    for hook in group.get("hooks", []):
        rule = re.fullmatch(r"Bash\((.*)\)", hook.get("if") or "Bash(*)")
        words = rule[1].replace("*", " ").strip() if rule else None
        # true and false ignore arguments, so only a filter that starts with * can be met.
        yield words if rule and rule[1].startswith("*") and re.fullmatch(r"[\w ./-]*", words) else None


def tool_plan(hooks, folder):
    """A prompt and permissions that make the tool hooks' matchers come true."""
    note = Path(folder) / "note.txt"
    note.write_text("one\n")
    tries = {"Read": (f"read {note}", "Read"),
             "Edit": (f"use Edit to change `one` to `two` in {note}", "Edit"),
             "Write": (f"use Write to create {folder}/new.txt containing x", "Write")}
    steps, allowed = [], []
    for event in sorted(TOOL_EVENTS & set(hooks)):
        for group in hooks[event]:
            matcher = group.get("matcher") or "*"
            if matcher == "*" or re.fullmatch(matcher, "Bash"):
                for words in bash_words(group):
                    if words is not None:
                        command = f"{'false' if event == 'PostToolUseFailure' else 'true'} {words}".strip()
                        steps.append(f"run the shell command `{command}`")
                        allowed.append(f"Bash({command})")
            if matcher != "*" and event != "PostToolUseFailure":
                for tool, (step, rule) in tries.items():
                    if re.fullmatch(matcher, tool):
                        steps.append(step)
                        allowed.append(rule)
    steps, allowed = list(dict.fromkeys(steps)), list(dict.fromkeys(allowed))
    if not steps:
        return "Reply with the single word ready.", []
    return ("This is a test of tool hooks. Make every call even if one fails or is blocked, one at a time: "
            + "; then ".join(steps) + ". Then reply with the single word ready."), allowed


def judge_hooks(declared, ran, require, blocks):
    """ran: (event, exit code, detail) for every hook command that finished."""
    failures, notes = [], []
    fired = {event for event, _, _ in ran}
    for event in sorted((declared | require) - fired):
        (failures if event in ALWAYS | require else notes).append(f"hook event did not fire: {event}")
    for event, code, detail in ran:
        # A missing script also exits 2, so a block counts only when the caller expects one.
        if code != 0 and not (code == 2 and event in blocks):
            failures.append(f"hook on {event} exited {code}: {detail.strip()[-200:]}")
    return failures, notes


def verify_claude(args, extra, bundle, folder):
    prompt, allowed = (args.prompt, []) if args.prompt else tool_plan(bundle.hooks, folder)
    flags = [f"--allowedTools={','.join(allowed)}", f"--add-dir={folder}"] if allowed else []
    done = subprocess.run([sys.executable, args.harness, *flags, *extra, "-p", prompt, "--output-format",
                           "stream-json", "--verbose", "--include-hook-events"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True)
    events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    init = next((e for e in events if e.get("subtype") == "init"), None)
    if init is None:
        return [f"the run produced no init event: {done.stderr[-600:]}"], []
    ran = [(e.get("hook_event"), e.get("exit_code"), e.get("stderr") or e.get("output") or "")
           for e in events if e.get("subtype") == "hook_response"]
    failures, notes = judge_hooks(set(bundle.hooks), ran, set(args.require), set(args.expect_block))
    for event in sorted({r[0] for r in ran} - set(bundle.hooks)):
        failures.append(f"a hook the harness does not declare ran on {event}")
    name = bundle.meta["name"]
    plugins = [p["name"] for p in init.get("plugins", []) if p.get("path") != "builtin"]
    if plugins != [name]:
        failures.append(f"plugins loaded: {plugins}, expected only {name}")
    wants_mcp = any(a.split("=")[0] == "--mcp-config" for a in [*extra, *bundle.meta.get("args", [])])
    if init.get("mcp_servers") and not wants_mcp:
        failures.append(f"MCP servers loaded: {[s.get('name') for s in init['mcp_servers']]}")
    for kind, wanted in (("skills", bundle.skills), ("agents", bundle.agents)):
        missing = [w for w in wanted if f"{name}:{w}" not in init.get(kind, [])]
        if missing:
            failures.append(f"{kind} not listed: {missing}")
    if not any(e.get("type") == "result" and not e.get("is_error") for e in events):
        failures.append(f"the run did not finish successfully: {done.stderr[-600:]}")
    return failures, notes


def verify_codex(args, extra, bundle, folder):
    """Codex reports no hook events, so run a copy whose hook commands log their exit codes."""
    log, copy = Path(folder) / "hooks.log", Path(folder) / "harness"
    log.touch()
    for event, groups in bundle.hooks.items():
        for hook in (h for g in groups for h in g.get("hooks", []) if h.get("command")):
            hook["command"] = f"( {hook['command']}\n); rc=$?; echo {event} $rc >> '{log}'; exit $rc"
    with zipfile.ZipFile(args.harness) as old, zipfile.ZipFile(copy, "w") as new:
        for info in old.infolist():
            data = old.read(info)
            new.writestr(info, json.dumps({"hooks": bundle.hooks}) if info.filename == HOOKS else data)
    env = dict(os.environ, AGENT_HARNESS_HOME=str(Path(folder) / "state"))

    def run(*argv):
        return subprocess.run([sys.executable, str(copy), *argv], env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True)

    failures = []
    seen = run("debug", "prompt-input", "hi").stdout
    for skill in bundle.skills:
        if f"/{skill}/SKILL.md" not in seen:
            failures.append(f"skill not listed: {skill}")
    first = next((line for line in bundle.text.splitlines() if line.strip()), "")
    if json.dumps(first, ensure_ascii=False)[1:-1] not in seen:
        failures.append("the instructions did not reach the prompt")
    prompt = args.prompt or tool_plan({k: v for k, v in bundle.hooks.items() if k != "PostToolUseFailure"}, folder)[0]
    done = run("--dangerously-bypass-hook-trust", "exec", "--skip-git-repo-check", "--ephemeral", *extra, prompt)
    if done.returncode:
        failures.append(f"the run failed: {done.stderr[-600:]}")
    ran = [(event, int(code), "run it by hand to see why")
           for event, code in (line.split() for line in log.read_text().splitlines())]
    more, notes = judge_hooks(set(bundle.hooks), ran, set(args.require), set(args.expect_block))
    if bundle.hooks:
        notes.append("hook trust was bypassed for this check; normal runs need the hooks trusted")
    return failures + more, notes


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Arguments after -- go to the harness.")
    parser.add_argument("harness")
    parser.add_argument("--prompt", help="replaces the default, which exercises Bash, Read, Edit and Write hooks")
    parser.add_argument("--require", action="append", default=[], help="hook event that must fire")
    parser.add_argument("--expect-block", action="append", default=[], help="hook event meant to exit 2")
    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    args, extra = parser.parse_args(argv[:split]), argv[split + 1:]
    bundle = Bundle(args.harness)
    check = {"claude": verify_claude, "codex": verify_codex}.get(bundle.meta["agent"])
    if not check:
        sys.exit(f"no automatic check for {bundle.meta['agent']}; see SKILL.md")
    with tempfile.TemporaryDirectory() as folder:
        failures, notes = check(args, extra, bundle, os.path.realpath(folder))
    for label, lines in (("NOTE", notes), ("FAIL", failures)):
        for line in lines:
            print(label, line)
    if failures:
        sys.exit(1)
    print("PASS")


if __name__ == "__main__":
    main()
