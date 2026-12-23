import io, json, os, runpy, shutil, subprocess, sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
os.environ.setdefault("T3_ROUTER_CACHE", tempfile.mkdtemp(prefix="t3-router-tests-"))
import engine, t3route


class Availability(unittest.TestCase):
    """Excluded models, local thread budgets and remaining-quota checks."""

    def setUp(self):
        self.routes = json.loads(json.dumps(t3route.ROUTES))
        self.routes["cost_aware"] = False  # these cases pin the plain tier chain; CostAware covers peers
        self.cache = Path(tempfile.mkdtemp())
        for owner, target, value in ((t3route, "ROUTES", self.routes), (engine, "CACHE", self.cache)):
            patcher = patch.object(owner, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch("t3route.classify", return_value=("hard", ["x"]))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_excluded_model_falls_back_then_to_a_cheaper_tier(self):
        self.routes["exclude"] = ["claude-opus-5-6"]
        d = t3route.decide("tricky bug")
        self.assertEqual((d["tier"], d["model"]), ("hard", "claude-sonnet-5-6"))
        self.assertIn("claude-opus-5-6 (excluded in routes.json)", d["reason"])
        self.routes["fallbacks"] = {"hard": [["claude-fable-5-2", "low"]]}
        self.assertEqual(t3route.decide("tricky bug")["model"], "claude-fable-5-2")

    def test_override_still_reaches_an_excluded_model(self):
        self.routes["exclude"] = ["claude-opus-5-6"]
        self.assertEqual(t3route.decide("!opus fix it")["model"], "claude-opus-5-6")

    def test_thread_budget_counts_launches_in_the_window(self):
        self.routes["limits"] = {"claude-opus-5-6": {"max_threads": 2, "per_hours": 1}}
        for _ in range(2):
            self.assertEqual(t3route.decide("bug")["model"], "claude-opus-5-6")
            t3route.record_use("claude-opus-5-6")
        d = t3route.decide("bug")
        self.assertEqual(d["model"], "claude-sonnet-5-6")
        self.assertIn("2 of 2 threads used in the last 1 h", d["reason"])
        old = json.dumps({"t": 1, "model": "claude-opus-5-6"})
        (self.cache / "usage.jsonl").write_text(old + "\n")
        self.assertEqual(t3route.decide("bug")["model"], "claude-opus-5-6")

    def test_remaining_command_below_minimum_skips_and_failure_does_not(self):
        self.routes["limits"] = {"claude-opus-5-6": {"min_remaining_percent": 30, "remaining_command": "report"}}
        with patch("t3route.subprocess.run") as run:
            run.return_value.stdout = "12\n"
            d = t3route.decide("bug")
            self.assertEqual(d["model"], "claude-sonnet-5-6")
            self.assertIn("12% remaining, below 30%", d["reason"])
            run.return_value.stdout = "44 percent"
            self.assertEqual(t3route.decide("bug")["model"], "claude-opus-5-6")
            run.return_value.stdout = "unknown"
            self.assertEqual(t3route.decide("bug")["model"], "claude-opus-5-6")
            run.side_effect = OSError
            self.assertEqual(t3route.decide("bug")["model"], "claude-opus-5-6")

    def test_nothing_available_refuses_with_every_reason(self):
        self.routes["exclude"] = ["claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"]
        with self.assertRaisesRegex(ValueError, "no model is available.*opus.*sonnet.*haiku"):
            t3route.decide("bug")

    def test_successful_launch_is_counted_and_dry_run_is_not(self):
        with patch("t3route.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = '{"threadId":"ok"}'
            t3route.decide("bug")
            self.assertFalse((self.cache / "usage.jsonl").exists())
            t3route.launch(t3route.decide("bug"), ".")
        self.assertEqual(t3route.threads_started("claude-opus-5-6", 1), 1)

    def test_custom_model_file_has_its_own_name_port_and_fit(self):
        model = self.cache / "mine.gguf"
        model.write_bytes(b"x")
        with patch.dict(os.environ, {"T3_ROUTER_MODEL_FILE": str(model)}):
            engine.model_size.cache_clear()
            try:
                self.assertEqual(engine.model_file(), model)
                self.assertEqual(engine.port(), 8769)
                tag = engine.model_tag()
                self.assertTrue(tag.startswith("custom-"))
                model.write_bytes(b"xy")
                self.assertNotEqual(engine.model_tag(), tag)
                model.unlink()
                with self.assertRaises(FileNotFoundError):
                    engine.ensure_server()
            finally:
                engine.model_size.cache_clear()


class CostAware(unittest.TestCase):
    """Choosing the cheaper capable peer, sparing scarce quota, and logging outcomes."""

    ROWS = {"extreme": [
        {"model": "claude-fable-5-2", "effort": "medium", "expected": 15.0},
        {"model": "gpt-6.3-astra", "effort": "medium", "expected": 6.0},
        {"model": "gemini-4-neon", "effort": "medium", "expected": 4.5}]}

    def setUp(self):
        self.routes = json.loads(json.dumps(t3route.ROUTES))
        self.routes.update(cost_aware=True, peers={"extreme": [["gpt-6.3-astra", "medium"], ["gemini-4-neon", "medium"]]})
        self.cache = Path(tempfile.mkdtemp())
        costs = self.cache / "costs.json"
        costs.write_text(json.dumps({"tiers": self.ROWS}))
        for owner, target, value in ((t3route, "ROUTES", self.routes), (engine, "CACHE", self.cache), (t3route, "COSTS_FILE", costs)):
            patcher = patch.object(owner, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_cheapest_capable_peer_replaces_the_tier_model(self):
        self.assertEqual(t3route.choose("extreme")[:2], ("gemini-4-neon", "medium"))

    def test_peer_substitution_is_explained_in_reason_and_trace(self):
        trace = {}
        with patch("t3route.classify", return_value=("extreme", ["x"])):
            d = t3route.decide("Redesign the scheduler", trace=trace)
        self.assertEqual(d["model"], "gemini-4-neon")
        self.assertIn("cost-aware peer over claude-fable-5-2", d["reason"])
        self.assertEqual(trace["peer_over"], "claude-fable-5-2")

    def test_shipped_hard_tier_stays_on_opus(self):
        routes = json.loads((ROOT / "harness/skill/t3-router/routes.json").read_bytes())
        self.assertNotIn("hard", routes.get("peers", {}))
        with patch.object(t3route, "ROUTES", routes), \
                patch.object(t3route, "COSTS_FILE", ROOT / "harness/skill/t3-router/costs.json"), \
                patch("t3route.classify", return_value=("hard", ["x"])):
            d = t3route.decide("Improve website UI/UX design and layout")
        self.assertEqual((d["tier"], d["model"], d["effort"]), ("hard", "claude-opus-5-6", "medium"))

    def test_switched_off_the_tier_keeps_its_own_model(self):
        self.routes["cost_aware"] = False
        self.assertEqual(t3route.choose("extreme")[:2], ("claude-fable-5-2", "medium"))

    def test_scarce_quota_moves_work_to_the_next_cheapest(self):
        self.routes["limits"] = {"gemini-4-neon": {"max_threads": 10}}
        for _ in range(7):  # 30% left: 4.5 / 0.3 = 15 is dearer than astra at 6
            t3route.record_use("gemini-4-neon")
        self.assertEqual(t3route.choose("extreme")[0], "gpt-6.3-astra")

    def test_spent_quota_skips_the_cheapest_and_says_why(self):
        self.routes["exclude"] = ["gemini-4-neon"]
        model, _, skipped = t3route.choose("extreme")
        self.assertEqual(model, "gpt-6.3-astra")
        self.assertIn("gemini-4-neon (excluded in routes.json)", skipped)

    def test_risky_work_stays_on_the_tier_models_and_never_goes_to_a_peer(self):
        model, _, skipped = t3route.choose("extreme", risky=True)
        self.assertEqual(model, "claude-fable-5-2")
        self.assertIn("gemini-4-neon (below risk floor)", skipped)
        self.routes["exclude"] = ["claude-fable-5-2", "claude-opus-5-6"]
        with self.assertRaisesRegex(ValueError, "below risk floor"):
            t3route.choose("extreme", risky=True)

    def test_an_entry_routes_json_no_longer_lists_is_ignored(self):
        self.routes["peers"] = {"extreme": [["gpt-6.3-astra", "medium"]]}
        self.assertEqual(t3route.choose("extreme")[0], "gpt-6.3-astra")

    def test_one_decision_runs_each_remaining_command_once(self):
        self.routes["limits"] = {m: {"remaining_command": "left " + m, "min_remaining_percent": 20}
                                 for m in ("gemini-4-neon", "gpt-6.3-astra")}
        with patch("t3route.classify", return_value=("extreme", ["x"])), patch("t3route.subprocess.run") as run:
            run.return_value.stdout = "10\n"
            self.assertEqual(t3route.decide("Redesign the scheduler")["model"], "claude-fable-5-2")
            self.assertEqual(sorted(c.args[0][1] for c in run.call_args_list), ["gemini-4-neon", "gpt-6.3-astra"])
            run.return_value.stdout = "90\n"  # the next decision asks again
            self.assertEqual(t3route.decide("Redesign the scheduler")["model"], "gemini-4-neon")

    def test_missing_costs_file_falls_back_to_the_tier_model(self):
        t3route.COSTS_FILE.unlink()
        self.assertEqual(t3route.choose("extreme")[0], "claude-fable-5-2")

    def test_calibrated_pass_probs_drive_per_prompt_expected_cost_and_respect_risk_floor(self):
        rows = {"extreme": [
            {"model": "claude-sonnet-5-6", "effort": "medium", "run": 1.0, "expected": 1.07},
            {"model": "claude-fable-5-2", "effort": "medium", "run": 4.8, "expected": 4.86},
        ]}
        self.routes["peers"] = {"extreme": [["claude-sonnet-5-6", "medium"]]}
        t3route.COSTS_FILE.write_text(json.dumps({"failure_cost": 5.0, "tiers": rows}))
        # Exact-ID match: high Sonnet pass prob (0.95): 1.0 + 0.05*5 = 1.25 < Fable 4.8 + 0.02*5 = 4.90 -> Sonnet.
        high_p = {"claude-sonnet-5-6": 0.95, "claude-fable-5-2": 0.98}
        self.assertEqual(t3route.choose("extreme", pass_probs=high_p)[0], "claude-sonnet-5-6")
        # Exact-ID match: low Sonnet pass prob (0.10): 1.0 + 0.90*5 = 5.50 > Fable 4.8 + 0.05*5 = 5.05 -> Fable.
        low_p = {"claude-sonnet-5-6": 0.10, "claude-fable-5-2": 0.95}
        self.assertEqual(t3route.choose("extreme", pass_probs=low_p)[0], "claude-fable-5-2")
        # 4.6 grades must never be mapped to 5.x models; falls back to static expected cost (Sonnet 1.07 < Fable 4.86).
        old_gen = {"claude-sonnet-4-6": 0.01, "claude-opus-4-6": 0.99}
        self.assertEqual(t3route.choose("extreme", pass_probs=old_gen)[0], "claude-sonnet-5-6")
        # Partial coverage (only one candidate has a probability) must fall back to static expected for all.
        partial = {"claude-sonnet-5-6": 0.01}
        self.assertEqual(t3route.choose("extreme", pass_probs=partial)[0], "claude-sonnet-5-6")
        # Risky prompt never uses a peer below the risk floor, even at 0.99 predicted pass prob.
        self.assertEqual(t3route.choose("extreme", risky=True, pass_probs={"claude-sonnet-5-6": 0.99, "claude-fable-5-2": 0.99})[0],
                         "claude-fable-5-2")

    def test_hybrid_choice_emits_calibrated_pass_probs_when_present(self):
        head = {
            "models": ["claude-opus-4-6", "claude-sonnet-4-6"],
            "bias": [0.2, -0.2],
            "weights": [[1.0, 0.0], [-1.0, 0.0]],
            "calibration": {
                "models": ["claude-opus-4-6", "claude-sonnet-4-6"],
                "bias": [0.0, 0.0],
                "scale": [2.0, 2.0],
                "weights": [[1.0, 0.0], [-1.0, 0.0]],
                "length_mean": 0.0,
                "length_std": 1.0,
            },
        }
        tier, detail = t3route.hybrid_choice(head, [1.0], "hello")
        self.assertEqual(tier, "hard")
        self.assertGreater(detail["pass_probs"]["claude-opus-4-6"], 0.85)
        self.assertLess(detail["pass_probs"]["claude-sonnet-4-6"], 0.15)

    def test_outcome_is_logged_beside_the_launch_and_never_counts_as_a_thread(self):
        t3route.record_use("claude-opus-5-6", tier="hard", effort="medium", thread="t1")
        t3route.record_outcome("t1", "rework")
        rows = [json.loads(l) for l in (self.cache / "usage.jsonl").read_text().splitlines()]
        self.assertEqual(rows[0]["thread"], "t1")
        self.assertEqual((rows[1]["thread"], rows[1]["outcome"]), ("t1", "rework"))
        self.assertEqual(t3route.threads_started("claude-opus-5-6", 1), 1)
        with self.assertRaises(ValueError):
            t3route.record_outcome("t1", "great")


class PlanMode(unittest.TestCase):
    """!plan and plan tiers: the planner model gets the instructions, the worker table and the task."""

    def setUp(self):
        self.routes = json.loads(json.dumps(t3route.ROUTES))
        self.cache = Path(tempfile.mkdtemp())
        costs = self.cache / "costs.json"
        costs.write_text(json.dumps({"tiers": {"standard": [
            {"model": "claude-haiku-5-5", "effort": "low", "expected": 0.2},
            {"model": "claude-sonnet-5-6", "effort": "medium", "expected": 1.1}]}}))
        for owner, target, value in ((t3route, "ROUTES", self.routes), (engine, "CACHE", self.cache), (t3route, "COSTS_FILE", costs)):
            patcher = patch.object(owner, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_plan_override_starts_the_planner_with_workers_cheapest_first(self):
        d = t3route.decide("!plan high Rebuild the importer")
        self.assertEqual((d["model"], d["effort"]), ("claude-opus-5-6", "high"))
        self.assertTrue(d["prompt"].endswith("Rebuild the importer"))
        text = d["prompt"]
        self.assertLess(text.index("claude-haiku-5-5, effort low"), text.index("claude-sonnet-5-6, effort medium"))
        self.assertNotIn("{workers}", text)

    def test_an_excluded_worker_is_not_offered(self):
        self.routes["exclude"] = ["claude-haiku-5-5"]
        self.assertNotIn("claude-haiku-5-5", t3route.decide("!plan Do it")["prompt"])

    def test_plan_override_needs_a_task(self):
        with self.assertRaises(ValueError):
            t3route.decide("!plan")

    def test_plan_tiers_start_off_and_risky_work_never_plans(self):
        with patch("t3route.classify", return_value=("extreme", ["x"])):
            self.assertNotIn("plan mode", t3route.decide("Redesign the scheduler")["reason"])
            self.routes["plan"]["tiers"] = ["extreme"]
            self.assertIn("plan mode", t3route.decide("Redesign the scheduler")["reason"])
            risky = t3route.decide("Redesign the scheduler to stop data loss")
            self.assertNotIn("plan mode", risky["reason"])


class Decide(unittest.TestCase):
    def setUp(self):
        self.real = t3route.classify
        t3route.classify = lambda prompt: ("trivial", ["x"])
        self.addCleanup(setattr, t3route, "classify", self.real)

    def test_risk_word_raises_the_tier(self):
        d = t3route.decide("customers get a double charge")
        self.assertEqual((d["model"], d["effort"]), ("claude-opus-5-6", "medium"))
        for word in ("leak", "leaks", "leaked", "leaking"):
            self.assertEqual(t3route.decide(word)["tier"], "hard")
        self.assertEqual(t3route.decide("bleak")["tier"], "trivial")

    def test_override_wins_and_is_stripped(self):
        d = t3route.decide("!fable max\ndelete the users table")
        self.assertEqual((d["model"], d["effort"], d["prompt"]), ("claude-fable-5-2", "max", "delete the users table"))

    def test_t3_notice_does_not_hide_an_override(self):
        d = t3route.decide("[T3 Code: this message came through T3 Code's tools.]\n\n!sonnet low\nSay ready")
        self.assertEqual((d["model"], d["effort"], d["prompt"]), ("claude-sonnet-5-6", "low", "Say ready"))

    def test_classifier_failure_uses_standard(self):
        t3route.classify = lambda prompt: (_ for _ in ()).throw(OSError())
        self.assertEqual(t3route.decide("rename x")["model"], "claude-sonnet-5-6")

    def test_background_does_not_force_a_large_model_for_one_explanation(self):
        with patch("t3route.classify", return_value=("extreme", ["example"])):
            task = "I am reading a poem about winter. Briefly explain the use of imagery in the opening line."
            decision = t3route.decide(task)
            self.assertEqual((decision["tier"], decision["prompt"]), ("standard", task))
            self.assertEqual(t3route.decide("!fable high " + task)["model"], "claude-fable-5-2")
        self.assertEqual(t3route.decide(task)["tier"], "trivial")

    def test_explanation_does_not_lower_risky_or_multistep_tasks(self):
        with patch("t3route.classify", return_value=("extreme", ["example"])):
            for task in ("Explain the race condition.", "Explain how to migrate a database.",
                         "Prove the theorem. Explain the idea.", "Explain the root cause of the outage.",
                         "Delete the files. Explain what happened.", "Explain this? What is the next step?"):
                self.assertEqual(t3route.decide(task)["tier"], "extreme", task)

    def test_effort_matches_provider_and_preserves_task(self):
        for separator in ("\r\n", "\t", " "):
            d = t3route.decide("!gemini max" + separator + "こんにちは")
            self.assertEqual((d["effort"], d["prompt"]), ("xhigh", "こんにちは"))
            with patch("t3route.subprocess.run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = '{"threadId":"ok"}'
                t3route.launch(d, ".")
                self.assertIn("thought_level=xhigh", run.call_args.args[0])
                self.assertEqual(run.call_args.kwargs["input"], "こんにちは")

    def test_evaluation_cannot_score_a_fallback_even_with_risk_floor(self):
        with patch("t3route.classify", side_effect=OSError):
            with self.assertRaises(OSError):
                t3route.decide("production database", strict=True)
            self.assertEqual(t3route.decide("production database")["tier"], "hard")

    def test_empty_cli_task_never_launches(self):
        with patch.object(sys, "argv", ["router", "!opus high"]), patch("t3route.launch") as launch:
            with self.assertRaises(SystemExit), patch.object(sys, "stderr"):
                t3route.main()
            launch.assert_not_called()


class Evaluation(unittest.TestCase):
    def score(self, classify):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cases.json"
            path.write_text(json.dumps([
                {"prompt": "add pagination to the /users endpoint", "tier": "standard"},
                {"prompt": "test fixture unrelated to training", "tier": "hard"},
            ]))
            with patch.object(sys, "argv", ["run.py", str(path)]), \
                    patch.object(sys, "stdout", io.StringIO()) as output, \
                    patch("t3route.classify", side_effect=classify):
                runpy.run_path(str(ROOT / "evals/run.py"))
                return output.getvalue()

    def test_separates_training_matches(self):
        report = self.score(lambda _: ("standard", []))
        self.assertIn("exact 1/2", report)
        self.assertIn("exact excluding training prompts 0/1", report)

    def test_stops_instead_of_counting_default_predictions(self):
        with self.assertRaisesRegex(SystemExit, "Cannot score prompt 1"):
            self.score(OSError("offline"))


class Model(unittest.TestCase):
    def test_wrong_server_never_receives_a_prompt(self):
        response = io.BytesIO(b'{"data":[{"id":"unrelated.gguf"}]}')
        with patch("engine.model_size", return_value="0.6B"), \
                patch.object(engine.LOCAL, "open", return_value=response) as request, \
                patch("engine.CACHE", Path(self.enter_cache())):
            d = t3route.decide("hello")
            self.assertEqual(d["tier"], "standard")
            self.assertIn("unavailable", d["reason"])
            request.assert_called_once_with(engine.base() + "/v1/models", timeout=1)

    def enter_cache(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        return cache.name

    def test_truncated_weights_are_rebuilt_and_reused(self):
        cache = Path(self.enter_cache())
        (cache / "examples.json").write_text('{"trivial":["one"],"hard":["two"]}')
        with patch("t3route.HERE", cache), patch("engine.CACHE", cache), \
                patch("engine.model_size", return_value="0.6B"), \
                patch("t3route.embed", side_effect=[[1, 0], [0, 1]] * 2) as embed:
            original = t3route.trained_model()
            next(cache.glob("ridge-*.json")).write_text('{"mean":')
            self.assertEqual(t3route.trained_model(), original)
            self.assertEqual(t3route.trained_model(), original)
            self.assertEqual(embed.call_count, 4)

    def test_hybrid_defaults_to_06b_unless_explicitly_overridden(self):
        self.addCleanup(engine.model_size.cache_clear)
        with patch.dict(os.environ, T3_ROUTER_MODEL="", T3_ROUTER_MODEL_FILE=""):
            engine.model_size.cache_clear()
            self.assertEqual(engine.model_size(), "0.6B")
            os.environ["T3_ROUTER_MODEL"] = "4B"
            engine.model_size.cache_clear()
            self.assertEqual(engine.model_size(), "4B")


class Fit(unittest.TestCase):
    def test_each_cluster_gets_its_own_tier(self):
        points = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        mean, weights = t3route.fit(points, [0, 1, 2, 3])
        for label, point in enumerate(points):
            scores = [sum((x - m) * w for x, m, w in zip(point, mean, row)) for row in weights]
            self.assertEqual(scores.index(max(scores)), label)


class Hook(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        shutil.copytree(ROOT / "harness/hooks", self.root / "hooks")
        shutil.copytree(ROOT / "harness/skill", self.root / "skills")
        self.calls = self.root / "calls"
        fake = self.root / "t3"
        if os.name == "nt":
            fake.with_suffix(".cmd").write_text(f'@"{sys.executable}" "%~dp0fake.py" %*\n')
        else:
            fake.write_text('#!/bin/sh\nexec "$TEST_PYTHON" "$T3_ROUTER_CACHE/fake.py" "$@"\n')
            fake.chmod(0o755)
        (self.root / "fake.py").write_text("""
import json, os, sys, time
from pathlib import Path
with Path(__file__).with_name("calls").open("a") as log:
    print(json.dumps([sys.argv[1:], sys.stdin.buffer.read().decode("utf-8")]), file=log)
time.sleep(float(os.environ["TEST_DELAY"]))
print(os.environ["TEST_REPLY"])
""")

    def run_hook(self, mode, prompt, *, delay=0, thread="T1"):
        cache = str(self.root)
        env = dict(os.environ, T3_ROUTER_CACHE=cache, T3_ROUTER_T3=str(self.root / "t3"),
                   TEST_PYTHON=sys.executable, TEST_DELAY=str(delay), TEST_REPLY=json.dumps({"threadId": thread}))
        event = {"prompt": prompt, "permission_mode": mode, "session_id": "s", "cwd": cache}
        # the hook imports from ../skills, the built layout
        out = subprocess.run([sys.executable, str(self.root / "hooks/route.py")], input=json.dumps(event),
                             env=env, capture_output=True, text=True, check=True).stdout
        result = json.loads(out)
        self.assertIs(result["continue"], False)
        return result["stopReason"]

    def test_launches_once_and_only_with_full_access(self):
        self.assertIn("Nothing was started", self.run_hook("default", "!haiku say hi"))
        self.assertIn("Started thread T1", self.run_hook("bypassPermissions", "!haiku say hi"))
        self.assertIn("already started", self.run_hook("bypassPermissions", "thanks"))
        self.assertIn("already started", self.run_hook("bypassPermissions", "!newsletter"))
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        self.assertIn("Started thread", self.run_hook("bypassPermissions", "!new !opus fix it"))
        self.assertIn("no task", self.run_hook("bypassPermissions", "!new !opus"))
        self.assertEqual(len(self.calls.read_text().splitlines()), 2)

    def test_invalid_routes_still_block_the_message(self):
        (self.root / "skills/t3-router/routes.json").write_text("{")
        self.assertIn("routes.json", self.run_hook("bypassPermissions", "!haiku hi"))
        self.assertFalse(self.calls.exists())

    def test_forwards_utf8_on_stdin(self):
        self.assertIn("effort xhigh", self.run_hook("bypassPermissions", "!gemini max\r\nこんにちは"))
        args, task = json.loads(self.calls.read_text())
        self.assertEqual(task, "こんにちは")
        self.assertIn("thought_level=xhigh", args)
        self.assertNotIn(task, args)

    def test_unconfirmed_launch_does_not_retry_automatically(self):
        for _ in range(2):
            self.assertIn("sidebar", self.run_hook("bypassPermissions", "!opus fix", thread=None))
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)

    def test_concurrent_submissions_launch_once(self):
        with ThreadPoolExecutor(2) as pool:
            replies = list(pool.map(lambda _: self.run_hook("bypassPermissions", "!opus fix", delay=0.5), range(2)))
        self.assertEqual(len(self.calls.read_text().splitlines()), 1, replies)
        self.assertEqual(sum("Started thread T1" in r for r in replies), 1, replies)


if __name__ == "__main__":
    unittest.main()
