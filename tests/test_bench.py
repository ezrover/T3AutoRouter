"""Local benchmark controls. No downloads, inference or changes to saved runs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals/local"))
import bench
import compare


class Benchmark(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_gpu_only_without_gpu_stops_before_fetch(self):
        argv = ["bench.py", "--server", "server", "--devices", "gpu", "--work", str(self.root)]
        with patch.object(sys, "argv", argv), patch.object(bench, "HERE", self.root), \
                patch.object(bench.shutil, "which", return_value="tool"), \
                patch.object(bench, "hardware", return_value={"gpu": []}), \
                patch.object(bench, "fetch", side_effect=AssertionError("download attempted")), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")):
            with self.assertRaisesRegex(SystemExit, "no GPU"):
                bench.main()

    def test_changed_prompts_with_identical_tiers_cannot_be_paired(self):
        run = json.loads(next((ROOT / "evals/local/results").glob("*/*.json")).read_bytes())
        run["holdout_sha256"] = "0" * 64
        path = self.root / "old.json"
        path.write_text(json.dumps(run))
        with self.assertRaisesRegex(SystemExit, "holdout"):
            compare.pair(path, path)

    def test_incomplete_legacy_runs_cannot_be_paired(self):
        path = self.root / "partial.json"
        path.write_text(json.dumps({"name": "a", "exact": 1, "n": 1, "rows": [["trivial", "trivial"]]}))
        with self.assertRaisesRegex(SystemExit, "holdout"):
            compare.pair(path, path)


if __name__ == "__main__":
    unittest.main()
