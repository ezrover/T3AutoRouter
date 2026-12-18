"""The harness launcher's build cache on this platform: parallel repair and pruning of unused builds."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

LAUNCHER = Path(__file__).resolve().parents[1] / "vendor/harnessify/scripts/launcher.py"
SOURCE = LAUNCHER.read_text(encoding="utf-8").rstrip()
assert SOURCE.endswith("\nmain()")
LIBRARY = SOURCE[:-len("main()")]  # everything but the call that starts an agent


def launcher():
    namespace = {"__name__": "launcher"}
    exec(compile(LIBRARY, str(LAUNCHER), "exec"), namespace)
    return namespace


INSTALL = LIBRARY + """
from pathlib import Path
install(Path(sys.argv[1]), Path(sys.argv[2]))
assert (Path(sys.argv[2]) / "plugin" / "skill.md").read_text() == "skill"
"""


class Builds(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.archive = self.root / "app.zip"
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("bundle/plugin/skill.md", "skill")
        self.builds = self.root / "builds"
        self.builds.mkdir()

    def test_parallel_launches_repair_a_damaged_build_once(self):
        bundle = self.builds / "current"
        (bundle / "plugin").mkdir(parents=True)
        (bundle / "plugin" / "skill.md").write_text("half")  # no .complete marker
        runs = [subprocess.Popen([sys.executable, "-c", INSTALL, str(self.archive), str(bundle)],
                                 stderr=subprocess.PIPE, text=True) for _ in range(6)]
        for run in runs:
            with run.stderr:
                self.assertEqual(run.wait(timeout=60), 0, run.stderr.read())
        self.assertTrue((bundle / ".complete").exists())
        damaged = [p for p in self.builds.iterdir() if p.name.startswith(".damaged-")]
        self.assertEqual(len(damaged), 1, "the damaged copy was moved more than once")

    def test_only_old_builds_nobody_holds_are_removed(self):
        ns = launcher()
        old = time.time() - 30 * 86400
        for name in ("unused", "held", "recent"):
            (self.builds / name / "lib").mkdir(parents=True)
            (self.builds / name / "lib" / "model.gguf").write_bytes(b"weights")
        ns["hold"](self.builds / "held")
        for name in ("unused", "held"):
            os.utime(self.builds / name, (old, old))
        current = self.builds / "current"
        ns["install"](self.archive, current)
        left = sorted(p.name for p in self.builds.iterdir() if p.is_dir() and not p.name.startswith(".trash-"))
        self.assertEqual(left, ["current", "held", "recent"])
        self.assertFalse(any(self.builds.glob(".trash-*/build/lib/model.gguf")))
        for held in ns["HELD"]:
            held.close()


if __name__ == "__main__":
    unittest.main()
