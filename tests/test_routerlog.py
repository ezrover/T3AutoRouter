import json, os, runpy, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
os.environ.setdefault("T3_ROUTER_CACHE", tempfile.mkdtemp(prefix="t3-router-tests-"))
import routerlog, t3route


def today():
    return datetime.now().astimezone().strftime("%Y-%m-%d")


class LogCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="t3-router-log-")
        patcher = patch.dict(os.environ, {"T3_ROUTER_LOG_DIR": self.dir})
        patcher.start()
        self.addCleanup(patcher.stop)

    def events(self, kind=None):
        rows = routerlog.read_day(t3route.CACHE, today())
        return [r for r in rows if kind in (None, r["kind"])]


class Writing(LogCase):
    def test_event_lands_in_todays_file_with_a_timestamp(self):
        self.assertTrue(routerlog.write(t3route.CACHE, "x", a=1))
        self.assertEqual(os.listdir(self.dir), [today() + ".jsonl"])
        row = self.events("x")[0]
        self.assertEqual(row["a"], 1)
        self.assertEqual(datetime.fromisoformat(row["ts"]).date().isoformat(), today())

    def test_long_text_is_cut_and_marked(self):
        routerlog.write(t3route.CACHE, "x", text="a" * (routerlog.LIMIT + 50), nested={"k": ["b" * (routerlog.LIMIT + 1)]})
        row = self.events("x")[0]
        self.assertIn("50 more characters", row["text"])
        self.assertIn("1 more characters", row["nested"]["k"][0])

    def test_off_switch_and_unwritable_dir_never_raise(self):
        with patch.dict(os.environ, {"T3_ROUTER_LOG": "off"}):
            self.assertFalse(routerlog.write(t3route.CACHE, "x"))
        blocker = Path(self.dir) / "file"
        blocker.write_text("")
        with patch.dict(os.environ, {"T3_ROUTER_LOG_DIR": str(blocker / "sub")}):
            self.assertFalse(routerlog.write(t3route.CACHE, "x"))
        self.assertEqual(self.events(), [])

    def test_prune_keeps_recent_days_only(self):
        old = (datetime.now() - timedelta(days=100)).strftime("%Y-%m-%d")
        (Path(self.dir) / f"{old}.jsonl").write_text("{}\n")
        routerlog.write(t3route.CACHE, "x")
        self.assertEqual(routerlog.prune(t3route.CACHE), [old])
        self.assertEqual(routerlog.days(t3route.CACHE), [today()])


class Router(LogCase):
    def test_decision_logs_prompt_reasoning_and_choice(self):
        with patch.object(t3route, "classify", return_value=("standard", {"hybrid": "claude-sonnet-4-6", "scores": {"a": 1.5}})):
            d = t3route.decide("Rename the helper in utils")
        row = self.events("decision")[0]
        self.assertEqual(row["prompt"], "Rename the helper in utils")
        self.assertEqual((row["model"], row["effort"]), (d["model"], d["effort"]))
        self.assertEqual(row["trace"]["classifier"]["scores"], {"a": 1.5})
        self.assertIsNone(row["trace"]["risk_word"])

    def test_risk_floor_and_classifier_failure_are_in_the_trace(self):
        with patch.object(t3route, "classify", side_effect=RuntimeError("engine down")):
            t3route.decide("Fix the data loss")
        trace = self.events("decision")[0]["trace"]
        self.assertIn("engine down", trace["classifier_error"])
        self.assertEqual(trace["raised_from"], "standard")
        self.assertEqual(trace["risk_word"], "data loss")

    def test_override_and_failed_decision_are_logged(self):
        t3route.decide("!opus fix it")
        self.assertEqual(self.events("decision")[0]["trace"]["override"], "opus")
        with self.assertRaises(ValueError):
            t3route.decide("!opus")
        self.assertEqual(self.events("decision_failed")[0]["prompt"], "!opus")

    def test_launch_logs_the_tool_call_and_the_thread(self):
        done = subprocess.CompletedProcess([], 0, stdout='{"threadId":"th-1"}', stderr="")
        with patch.object(t3route.subprocess, "run", return_value=done):
            t3route.launch({"model": "claude-opus-5-5", "effort": "medium", "prompt": "do it", "tier": "hard"}, "proj")
        tool, launch = self.events("tool")[0], self.events("launch")[0]
        self.assertEqual(tool["returncode"], 0)
        self.assertIn("thread", tool["argv"])
        self.assertEqual((launch["thread"], launch["tier"]), ("th-1", "hard"))

    def test_failed_launch_keeps_the_error_text(self):
        bad = subprocess.CompletedProcess([], 1, stdout="", stderr="no server")
        with patch.object(t3route.subprocess, "run", return_value=bad):
            with self.assertRaises(RuntimeError):
                t3route.launch({"model": "claude-opus-5-5", "effort": "medium", "prompt": "x"}, "proj")
        self.assertEqual(self.events("tool")[0]["stderr"], "no server")

    def test_outcome_is_logged(self):
        t3route.record_outcome("th-1", "rework")
        self.assertEqual(self.events("outcome")[0]["outcome"], "rework")


class Collecting(LogCase):
    def snapshot(self, settled):
        return {"state": {"status": "completed", "settled": settled}, "messages": [{"role": "assistant", "text": "Done."}]}

    def test_finished_threads_get_their_messages_logged_once(self):
        t3route.event("launch", thread="th-1", model="m", effort="medium", tier="standard")
        with patch.object(t3route, "thread_snapshot", return_value=self.snapshot(True)) as snap:
            self.assertEqual(t3route.collect(), 1)
            self.assertEqual(t3route.collect(), 0)
        self.assertEqual(snap.call_count, 1)
        self.assertEqual(self.events("result")[0]["messages"][0]["text"], "Done.")

    def test_running_threads_are_looked_at_again(self):
        t3route.event("launch", thread="th-2", model="m", effort="medium", tier="standard")
        with patch.object(t3route, "thread_snapshot", side_effect=[self.snapshot(False), self.snapshot(True)]):
            self.assertEqual(t3route.collect(), 0)
            self.assertEqual(t3route.collect(), 1)

    def test_unreachable_t3_logs_the_error_and_does_not_raise(self):
        t3route.event("launch", thread="th-3", model="m", effort="medium", tier="standard")
        with patch.object(t3route.subprocess, "run", side_effect=OSError("no t3")):
            self.assertEqual(t3route.collect(), 0)
        self.assertIn("no t3", self.events("result")[0]["error"])


class Review(LogCase):
    def setUp(self):
        super().setUp()
        self.review = runpy.run_path(str(ROOT / "skills/improve-t3-router/scripts/review.py"), run_name="review")
        self.review["CACHE"] = t3route.CACHE
        self.review["routerlog"].__dict__  # same module object as t3route's

    def test_digest_counts_routes_flags_and_failures(self):
        t3route.event("decision", prompt="p1", tier="hard", model="opus", effort="medium", reason="r",
                      trace={"risk_word": "data loss", "raised_from": "standard"})
        t3route.event("decision", prompt="p2", tier=None, model="opus", effort="medium", reason="r", trace={"override": "opus"})
        t3route.event("launch", thread="th-1", model="opus", tier="hard")
        t3route.event("tool", name="t3 thread start", returncode=1, stderr="boom")
        t3route.event("outcome", thread="th-1", outcome="rework")
        d = self.review["digest"](today())
        self.assertEqual(d["routes"], {"hard -> opus medium": 1, "override -> opus medium": 1})
        self.assertEqual(d["failed_or_rework_threads"], ["th-1"])
        self.assertEqual(d["unfinished_threads"], ["th-1"])
        self.assertEqual(d["tool_failures"][0]["error"], "boom")
        self.assertEqual(len(d["flagged_decisions"]), 2)

    def test_empty_day_says_so(self):
        self.assertEqual(self.review["digest"]("2000-01-01")["events"], 0)

    def test_change_stays_pending_until_a_verdict_closes_it(self):
        write = lambda **e: routerlog.write(t3route.CACHE, "journal", **e)
        write(entry="change", id="c1", verify_on="2000-01-02")
        write(entry="change", id="c2", verify_on="2999-01-01")
        write(entry="change", id="c3", verify_on="2000-01-02")
        write(entry="verdict", change_id="c3", result="confirmed")
        self.assertEqual([e["id"] for e in self.review["pending"](today())], ["c1"])


if __name__ == "__main__":
    unittest.main()
