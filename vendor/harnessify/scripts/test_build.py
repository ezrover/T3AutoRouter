import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

BUILD = Path(__file__).with_name("build.py")
FAKE = """#!/usr/bin/env python3
import json, os, sys
print(json.dumps({"argv": sys.argv[1:], "codex_home": os.environ.get("CODEX_HOME"),
                  "pi_home": os.environ.get("PI_CODING_AGENT_DIR"),
                  "hooks": os.environ["HARNESS_HOOKS"], "root": os.environ["HARNESS_ROOT"],
                  "plugin_dirs": os.environ.get("CLAUDE_CODE_PLUGIN_DIRS"),
                  "bg_wait": os.environ.get("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS")}))
"""


@pytest.fixture
def setup(tmp_path):
    for agent in ("claude", "codex", "pi"):
        fake = tmp_path / "bin" / agent
        fake.parent.mkdir(exist_ok=True)
        fake.write_text(FAKE)
        fake.chmod(0o755)
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "SKILL.md").write_text("demo skill")
    (tmp_path / "hooks").mkdir()
    (tmp_path / "hooks" / "hooks.json").write_text('{"hooks": {}}')
    (tmp_path / "AGENTS.md").write_text("be brief")
    (tmp_path / "rule.md").write_text("test first")
    (tmp_path / "userhome").mkdir()
    (tmp_path / "userhome" / "auth.json").write_text("{}")
    env = dict(os.environ, PATH=f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
               AGENT_HARNESS_HOME=str(tmp_path / "state"), CODEX_HOME=str(tmp_path / "userhome"))
    return tmp_path, env


def build(tmp, env, agent, *extra):
    out = tmp / f"h-{agent}"
    result = subprocess.run(
        [sys.executable, str(BUILD), "--agent", agent, "--name", "h", "--out", str(out),
         "--skill", str(tmp / "demo"), "--hooks", str(tmp / "hooks"),
         "--agents-md", str(tmp / "AGENTS.md"), "--rules", str(tmp / "rule.md"), *extra],
        env=env, capture_output=True, text=True)
    return out, result


def run(out, env):
    done = subprocess.run([sys.executable, str(out), "-p", "hi"], env=env,
                          capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_claude_gets_bundle_and_passthrough(setup):
    tmp, env = setup
    out, result = build(tmp, env, "claude")
    assert result.returncode == 0, result.stderr
    env.pop("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS", None)
    seen = run(out, env)
    argv = seen["argv"]
    assert seen["bg_wait"] == "0"
    # A boolean flag right before the prompt: nothing can swallow it.
    assert argv[-3:] == ["--strict-mcp-config", "-p", "hi"]
    assert argv[argv.index("--setting-sources") + 1] == ""
    plugin = Path(argv[argv.index("--plugin-dir") + 1])
    assert (plugin / "skills" / "demo" / "SKILL.md").read_text() == "demo skill"
    context = Path(argv[argv.index("--add-dir") + 1])
    assert (context / "CLAUDE.md").read_text() == "be brief\n\ntest first"


def test_codex_gets_isolated_home(setup):
    tmp, env = setup
    out, result = build(tmp, env, "codex")
    assert result.returncode == 0, result.stderr
    seen = run(out, env)
    home = Path(seen["codex_home"])
    assert home == tmp / "state" / "h" / "codex-home"
    assert (home / "AGENTS.md").read_text() == "be brief\n\ntest first"
    assert (home / "skills" / "demo" / "SKILL.md").is_file()
    assert (home / "hooks.json").is_file()
    assert (home / "auth.json").resolve() == (tmp / "userhome" / "auth.json").resolve()
    assert seen["argv"] == ["-p", "hi"]


def test_claude_defaults_and_subagent(setup):
    tmp, env = setup
    (tmp / "reader.md").write_text("reader agent")
    out, result = build(tmp, env, "claude", "--model", "m1", "--effort", "high",
                        "--subagent", str(tmp / "reader.md"))
    assert result.returncode == 0, result.stderr
    argv = run(out, env)["argv"]
    assert argv[argv.index("--model") + 1] == "m1"
    assert argv[argv.index("--effort") + 1] == "high"
    assert argv.index("--effort") < argv.index("-p")
    plugin = Path(argv[argv.index("--plugin-dir") + 1])
    assert (plugin / "agents" / "reader.md").read_text() == "reader agent"


def test_lib_agent_args_and_no_inherited_mods(setup):
    tmp, env = setup
    (tmp / "lib").mkdir()
    (tmp / "lib" / "shared.py").write_text("X = 1")
    env["CLAUDE_CODE_PLUGIN_DIRS"] = "/someones/mod"
    out, result = build(tmp, env, "claude", "--lib", str(tmp / "lib"), "--agent-arg=--tools", "--agent-arg=Read")
    assert result.returncode == 0, result.stderr
    seen = run(out, env)
    assert seen["plugin_dirs"] is None
    assert (Path(seen["root"]) / "lib" / "shared.py").is_file()
    argv = seen["argv"]
    assert argv[argv.index("--tools") + 1] == "Read"
    assert argv[-2:] == ["-p", "hi"]


def test_only_long_unused_builds_are_pruned_and_broken_ones_repaired(setup):
    tmp, env = setup
    out, _ = build(tmp, env, "claude")
    builds = tmp / "state" / "h" / "builds"
    for name, age_days in (("old", 30), ("recent", 1)):
        (builds / name).mkdir(parents=True)
        stamp = time.time() - age_days * 86400
        os.utime(builds / name, (stamp, stamp))
    with zipfile.ZipFile(out) as z:
        current = builds / json.loads(z.read("meta.json"))["digest"]
    current.mkdir()  # an interrupted unpack: no .complete marker
    run(out, env)
    assert sorted(p.name for p in builds.iterdir() if p.is_dir() and not p.name.startswith(".damaged")) == sorted([current.name, "recent"])
    assert (current / "plugin" / "skills" / "demo" / "SKILL.md").is_file()


def test_codex_home_accepts_files_codex_made(setup):
    tmp, env = setup
    home = tmp / "state" / "h" / "codex-home"
    (home / "skills" / ".system").mkdir(parents=True)
    (home / "auth.json").write_text("harness login")
    (home / "hooks.json").write_text("stray")
    out, _ = build(tmp, env, "codex")
    run(out, env)
    run(out, env)
    assert (home / "skills" / ".system").is_dir()
    assert (home / "skills" / "demo" / "SKILL.md").is_file()
    assert (home / "auth.json").read_text() == "harness login"
    assert json.loads((home / "hooks.json").read_text()) == {"hooks": {}}


def test_pi_gets_only_the_bundle(setup):
    tmp, env = setup
    (tmp / "hooks" / "guard.ts").write_text("export default () => {}")
    out, result = build(tmp, env, "pi", "--model", "m1", "--effort", "high")
    assert result.returncode == 0, result.stderr
    seen = run(out, env)
    argv = seen["argv"]
    assert {"--no-extensions", "--no-skills", "--no-context-files"} <= set(argv)
    assert (Path(argv[argv.index("--skill") + 1]) / "SKILL.md").is_file()
    assert argv[argv.index("--extension") + 1].endswith("guard.ts")
    assert argv[argv.index("--thinking") + 1] == "high"
    assert Path(seen["pi_home"]) == tmp / "state" / "h" / "pi-home"


def test_live_session_keeps_its_old_build(setup):
    tmp, env = setup
    out, _ = build(tmp, env, "claude")
    (tmp / "bin" / "claude").write_text("#!/bin/sh\necho up\nread line\n")
    live = subprocess.Popen([sys.executable, str(out)], env=env, text=True,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert live.stdout.readline() == "up\n"
    builds = tmp / "state" / "h" / "builds"
    old = next(p for p in builds.iterdir() if p.is_dir())
    month = time.time() - 30 * 86400

    def launch_new(rule):
        (tmp / "rule.md").write_text(rule)
        os.utime(old, (month, month))
        subprocess.run([sys.executable, str(build(tmp, env, "claude")[0])], env=env,
                       stdin=subprocess.DEVNULL, check=False)

    launch_new("v2")
    assert old.is_dir()
    live.communicate("\n")
    launch_new("v3")
    assert not old.exists()


def test_parallel_first_launches(setup):
    tmp, env = setup
    out, _ = build(tmp, env, "claude")
    runs = [subprocess.Popen([sys.executable, str(out)], env=env, stdout=subprocess.DEVNULL,
                             stderr=subprocess.PIPE, text=True) for _ in range(12)]
    assert [r.communicate()[1] for r in runs] == [""] * 12


def test_linked_folders_are_packed_and_duplicate_subagents_refused(setup):
    tmp, env = setup
    (tmp / "shared").mkdir()
    (tmp / "shared" / "tool.py").write_text("X = 1")
    (tmp / "demo" / "scripts").symlink_to(tmp / "shared")
    (tmp / "demo" / "loop").symlink_to(tmp / "demo")
    out, result = build(tmp, env, "claude")
    assert result.returncode == 0, result.stderr
    with zipfile.ZipFile(out) as z:
        packed = [n for n in z.namelist() if "/demo/" in n]
    assert sorted(packed) == ["bundle/plugin/skills/demo/SKILL.md", "bundle/plugin/skills/demo/scripts/tool.py"]
    for folder in ("a", "b"):
        (tmp / folder).mkdir()
        (tmp / folder / "r.md").write_text("x")
    _, result = build(tmp, env, "claude", "--subagent", str(tmp / "a" / "r.md"), "--subagent", str(tmp / "b" / "r.md"))
    assert "two subagent files" in result.stderr


@pytest.mark.parametrize("extra_plugin, code, flags, expected", [
    ([], 0, [], 0), ([{"name": "mine", "path": "/x"}], 0, [], 1),
    ([], 2, [], 1), ([], 2, ["--expect-block", "SessionStart"], 0)])
def test_verify_reads_what_loaded(setup, extra_plugin, code, flags, expected):
    tmp, env = setup
    (tmp / "hooks" / "hooks.json").write_text('{"hooks": {"SessionStart": [], "PreToolUse": []}}')
    (tmp / "reader-v2.md").write_text("---\nname: reader\n---\nread")
    out, _ = build(tmp, env, "claude", "--subagent", str(tmp / "reader-v2.md"))
    events = [{"type": "system", "subtype": "init", "mcp_servers": [], "skills": ["h:demo"], "agents": ["h:reader"],
               "plugins": [{"name": "h", "path": "/p"}, *extra_plugin]},
              {"type": "system", "subtype": "hook_response", "hook_event": "SessionStart", "exit_code": code},
              {"type": "result", "is_error": False}]
    (tmp / "bin" / "claude").write_text(
        "#!/usr/bin/env python3\n" + "".join(f"print({json.dumps(e)!r})\n" for e in events))
    done = subprocess.run([sys.executable, str(BUILD.with_name("verify.py")), str(out), *flags],
                          env=env, capture_output=True, text=True)
    assert done.returncode == expected, done.stdout + done.stderr
    assert "did not fire: PreToolUse" in done.stdout


def test_verify_prompt_meets_matchers_and_filters(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(BUILD.parent))
    import verify
    hook = {"type": "command", "command": "x"}
    prompt, allowed = verify.tool_plan({
        "PreToolUse": [{"matcher": "Edit|Write", "hooks": [hook]}],
        "PostToolUse": [{"matcher": "Bash", "hooks": [{**hook, "if": "Bash(git *)"}]}],
        "PostToolUseFailure": [{"matcher": "Bash", "hooks": [{**hook, "if": "Bash(*youtube*)"}]}]}, tmp_path)
    assert allowed == ["Bash(false youtube)", "Edit", "Write"]
    assert "`false youtube`" in prompt


def test_folder_without_skill_md_is_refused(setup):
    tmp, env = setup
    out, result = build(tmp, env, "claude", "--skill", str(tmp / "hooks"))
    assert result.returncode != 0
    assert not out.exists()
