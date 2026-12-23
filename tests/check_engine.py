"""Exercise a built CLI with a real engine, private cache and an unused port."""
import json
import os
import socket
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def check(launcher, cache, port):
    env = dict(os.environ, T3_ROUTER_PORT=str(port), T3_ROUTER_CACHE=str(cache),
               T3_ROUTER_EMBED_URL="local", T3_ROUTER_MODEL="0.6B", T3_ROUTER_MODEL_FILE="")

    def run(*args):
        return subprocess.check_output([launcher, *args], env=env, text=True, timeout=120).strip()

    def engine(action):
        return run("--router-engine", action)

    state = cache / f"engine-{port}.json"
    assert engine("status").startswith("Stopped")
    try:
        with ThreadPoolExecutor(4) as pool:
            replies = list(pool.map(engine, ["start"] * 4))
        assert sum(s.startswith("Engine ready") for s in replies) == 1, replies
        assert sum(s.startswith("Already running") for s in replies) == 3, replies
        first = json.loads(state.read_bytes())
        assert "medium" in run("--router-check", "Fix the flaky scheduler tests")
        assert engine("status").startswith("Already running")
        assert json.loads(state.read_bytes()) == first
        assert engine("stop").startswith("Stopped router")
        assert engine("stop").startswith("No router-managed")
        assert engine("status").startswith("Stopped")
        run("--router-check", "!opus review")
        assert not state.exists()
        run("--router-check", "Debug the retry queue")
        assert json.loads(state.read_bytes())["token"] != first["token"]
        print("PASS concurrent start, warm reuse, repeated stop, override and automatic restart")
    finally:
        engine("stop")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        check(Path(sys.argv[1]).resolve(strict=True), Path(folder), port)
