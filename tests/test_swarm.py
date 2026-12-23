import json, os, shlex, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
os.environ.setdefault("T3_ROUTER_CACHE", tempfile.mkdtemp(prefix="t3-router-tests-"))
import swarm
import engine, t3route

PY = shlex.quote(Path(sys.executable).as_posix())


def contains(word):
    """A check command: exits 0 only when check.py finds the word in the file it is given."""
    return f"{PY} check.py {word}"


class Swarm(unittest.TestCase):
    def setUp(self):
        self.cache = Path(tempfile.mkdtemp())
        for patcher in (patch.object(engine, "CACHE", self.cache), patch.object(t3route, "classify", return_value=("standard", ["x"])),
                        patch.object(t3route, "quota", lambda model: (True, "", None))):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.project = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.project, ignore_errors=True)
        (self.project / "a.py").write_text("todo\n")
        (self.project / "b.py").write_text("todo\n")
        (self.project / "check.py").write_text("import sys\nname, word = 'a.py' if sys.argv[1] == 'a' else 'b.py', 'ok'\n"
                                               "sys.exit(0 if word in open(name).read() else 1)\n")
        self.manifest = {"project": str(self.project), "parts": [
            {"id": "a", "prompt": "write a.py", "owns": ["a.py"], "check": contains("a")},
            {"id": "b", "prompt": "write b.py", "owns": ["b.py"], "check": contains("b")}]}

    @staticmethod
    def writer(content="ok", extra=None, fail=()):
        calls = []

        def launcher(member, folder, timeout):
            calls.append(member["id"])
            if member["id"] not in fail:
                (Path(folder) / member["owns"][0]).write_text(content)
            for name in extra or []:
                (Path(folder) / name).write_text("stray")
            return {"exit": 0}
        launcher.calls = calls
        return launcher

    def test_each_part_is_routed_on_its_own_and_a_risk_word_floors_every_member(self):
        self.manifest["parts"][0].update(model="haiku", effort="low")
        self.manifest["parts"].append({"id": "c", "prompt": "write c.py", "owns": ["c.py"], "check": "x", "model": "opus", "effort": "high"})
        members = swarm.plan(self.manifest)
        self.assertEqual([(m["model"], m["effort"]) for m in members],
                         [("claude-haiku-5-5", "low"), ("claude-sonnet-5-6", "medium"), ("claude-opus-5-6", "high")])
        self.manifest["intent"] = "avoid any data loss"
        members = swarm.plan(self.manifest)
        self.assertEqual([m["model"] for m in members], ["claude-haiku-5-5", "claude-opus-5-6", "claude-opus-5-6"])  # overrides stay

    def test_the_manifest_is_refused_when_parts_could_collide_or_have_no_check(self):
        part = lambda **k: {"id": "z", "prompt": "p", "owns": ["z.py"], "check": "c", **k}
        for bad, text in ((self.manifest["parts"] + [part(id="a", owns=["x"])], "duplicate"),
                          (self.manifest["parts"] + [part(owns=["a.py"])], "overlapping"),
                          (self.manifest["parts"] + [part(owns=["src"]), part(id="y", owns=["src/m.py"])], "overlapping"),
                          ([part(owns=["../x"])], "inside the project"), ([part(owns=[])], "at least one"),
                          ([part(check="")], "check"), ([part(id=str(i), owns=[f"{i}.py"]) for i in range(7)], "1 to 6")):
            with self.assertRaisesRegex(ValueError, text):
                swarm.plan({**self.manifest, "parts": bad})

    def test_a_clean_run_assembles_a_new_folder_and_never_touches_the_project(self):
        launcher = self.writer()
        report = swarm.run(self.manifest, launcher)
        self.assertEqual((report["status"], sorted(launcher.calls), report["project_untouched"]), ("pass", ["a", "b"], True))
        self.assertEqual((Path(report["out"]) / "a.py").read_text(), "ok")
        self.assertEqual((self.project / "a.py").read_text(), "todo\n")
        self.assertEqual(sorted(p.name for p in Path(report["out"]).parent.iterdir()), ["out"])  # member copies are removed

    def test_a_member_that_touches_another_path_is_rejected_and_nothing_of_it_is_assembled(self):
        report = swarm.run(self.manifest, self.writer(extra=["b.py"]))
        self.assertEqual(report["status"], "fail")
        self.assertEqual([m["status"] for m in report["members"]], ["scope", "done"])  # b may write b.py; a may not
        self.assertEqual(report["gate"], [])
        self.assertEqual((Path(report["out"]) / "a.py").read_text(), "todo\n")

    def test_a_failing_check_fails_the_swarm_and_names_the_part(self):
        report = swarm.run(self.manifest, self.writer(fail=("b",)))
        self.assertEqual(report["status"], "fail")
        self.assertEqual({g["id"]: g["pass"] for g in report["gate"]}, {"a": True, "b": False})

    def test_a_budget_below_the_estimate_starts_nothing_and_each_part_starts_once(self):
        launcher = self.writer()
        with patch.object(swarm, "estimate", return_value={"threads": 2, "expected_runs": 3.0, "unpriced": 0}):
            self.manifest["budget"] = 2.9
            with self.assertRaisesRegex(ValueError, "over the budget"):
                swarm.run(self.manifest, launcher)
            self.assertEqual(launcher.calls, [])
            self.manifest["budget"] = 3.0
            swarm.run(self.manifest, launcher)
        self.assertEqual(sorted(launcher.calls), ["a", "b"])

    def test_each_member_starts_its_own_thread_on_its_own_model(self):
        members = swarm.plan({**self.manifest, "parts": [{**self.manifest["parts"][0], "model": "haiku", "effort": "low"},
                                                         {**self.manifest["parts"][1], "model": "opus", "effort": "high"}]})
        seen = []
        with patch.object(swarm.subprocess, "run") as run:
            run.return_value.returncode = 0
            for m in members:
                swarm.launch_member(m, self.project, 5)
                seen.append([c.args[0] for c in run.call_args_list if "thread" in c.args[0]][-1])
        self.assertIn("claude-haiku-5-5", seen[0])
        self.assertIn("effort=low", seen[0])
        self.assertIn("claude-opus-5-6", seen[1])
        self.assertIn("effort=high", seen[1])
        self.assertTrue(all("--wait" in c and "--worktree" not in c for c in seen))


    def test_unsafe_ids_models_and_unpriced_budget_are_refused(self):
        for bad in ("out", "Out", "nul", "COM1", "aux.txt", "a/b", "../x", "..", ".", "a.", "a&b", "a b"):
            manifest = json.loads(json.dumps(self.manifest)); manifest["parts"][0]["id"] = bad
            with self.assertRaises(ValueError, msg=bad):
                swarm.plan(manifest)
        for extra in ({"model": "nosuchmodel"}, {"model": "haiku", "effort": "turbo"}, {"effort": "low"},
                      {"model": ["haiku"]}, {"model": "haiku", "effort": {}}):
            manifest = json.loads(json.dumps(self.manifest)); manifest["parts"][0].update(extra)
            with self.assertRaises(ValueError, msg=str(extra)):
                swarm.plan(manifest)
        manifest = json.loads(json.dumps(self.manifest)); manifest["parts"][0]["owns"] = "a.py"
        with self.assertRaises(ValueError):
            swarm.plan(manifest)
        for first, second in (("a", "A"), ("A", "a")):
            manifest = json.loads(json.dumps(self.manifest))
            manifest["parts"][0]["id"], manifest["parts"][1]["id"] = first, second
            with self.assertRaises(ValueError, msg=first + second):
                swarm.plan(manifest)
        manifest = json.loads(json.dumps(self.manifest)); manifest["budget"] = 100
        launcher = self.writer()
        with patch.object(swarm, "estimate", return_value={"threads": 2, "expected_runs": 0, "unpriced": 2}):
            with self.assertRaises(ValueError):
                swarm.run(manifest, launcher, Path(tempfile.mkdtemp()))
        self.assertEqual(launcher.calls, [])

    def test_a_run_that_changes_the_project_fails(self):
        def launcher(member, folder, timeout):
            (Path(folder) / member["owns"][0]).write_text("ok")
            (self.project / "stray.txt").write_text("leak")
            return {"exit": 0}
        report = swarm.run(self.manifest, launcher, Path(tempfile.mkdtemp()))
        self.assertEqual((report["status"], report["project_untouched"]), ("fail", False))

    def test_owns_are_normalised_and_parallel_zero_still_runs(self):
        manifest = json.loads(json.dumps(self.manifest)); manifest["max_parallel"] = 0
        manifest["parts"][0]["owns"] = ["./a.py"]
        launcher = self.writer()
        self.assertEqual(swarm.run(manifest, launcher, Path(tempfile.mkdtemp()))["status"], "pass")

    def test_main_without_run_starts_nothing(self):
        path = Path(tempfile.mkdtemp()) / "m.json"; path.write_text(json.dumps(self.manifest))
        with patch.object(swarm, "run", side_effect=AssertionError("started")):
            self.assertEqual(swarm.main(str(path), False), 0)


@unittest.skipUnless(subprocess.run([sys.executable, "-m", "pytest", "--version"], capture_output=True).returncode == 0, "needs pytest")
class GateKnownBad(unittest.TestCase):
    """The gate accepts a real task's reference solution and rejects it with any one module reverted (evals/outcomes/swarm_gate.py)."""

    def test_g01_has_no_false_accept_and_no_false_reject(self):
        sys.path.insert(0, str(ROOT / "evals/outcomes"))
        import swarm_gate
        self.assertEqual(swarm_gate.score(ROOT / "evals/outcomes/tasks/g01_ops_toolkit"), (5, 0, 0))


if __name__ == "__main__":
    unittest.main()
