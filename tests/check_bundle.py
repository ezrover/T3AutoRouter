"""Run the built launcher and its real hook with local Claude and T3 stand-ins."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    launcher = Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="router check ") as tmp:
        root = Path(tmp)
        env = dict(os.environ, AGENT_HARNESS_HOME=str(root / "home"),
                   T3_ROUTER_CACHE=str(root / "cache"), T3_ROUTER_T3=str(root / "t3"),
                   PATH=str(root) + os.pathsep + os.environ["PATH"])
        if os.name == "nt":
            assert launcher.suffix == ".exe"
            (root / "claude.cmd").write_text('@python "%HARNESS_HOOKS%\\route.py"\n')
            (root / "t3.cmd").write_text('@python "%~dp0capture.py" %*\n')
        else:
            for name, command in (("claude", '"$HARNESS_HOOKS/route.py"'), ("t3", 'capture.py "$@"')):
                path = root / name
                path.write_text("#!/bin/sh\nexec python3 " + command + "\n")
                path.chmod(0o755)
        (root / "capture.py").write_text(
            'import sys, json, pathlib\n'
            'pathlib.Path("received").write_text(json.dumps([sys.argv[1:], sys.stdin.buffer.read().decode()]))\n'
            'print(json.dumps({"threadId": "smoke"}))\n')
        event = {"cwd": tmp, "session_id": "bundle", "permission_mode": "bypassPermissions",
                 "prompt": "!sonnet high\nCheck café"}
        result = subprocess.run([launcher], cwd=tmp, env=env, input=json.dumps(event).encode(),
                                capture_output=True, timeout=45)
        assert result.returncode == 0, result.stderr
        reply = json.loads(result.stdout)
        assert reply["continue"] is False and "Started thread smoke" in reply["stopReason"], reply
        args, prompt = json.loads((root / "received").read_bytes())
        assert prompt == "Check café", prompt
        assert args == ["thread", "start", tmp, "-", "--provider", "claudeAgent", "--model",
                        "claude-sonnet-5-6", "--option", "effort=high", "--json"], args
        print(f"Passed on {sys.platform} with {launcher.name}")


if __name__ == "__main__":
    main()
