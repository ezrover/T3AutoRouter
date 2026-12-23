import json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals/outcomes"))
sys.dont_write_bytecode = True
import usage_cost, costs


def rollout(folder, cwd, totals):
    """A Codex rollout: a turn_context with the run folder, then running token totals."""
    lines = [{"type": "turn_context", "payload": {"cwd": cwd, "model": "gpt-6.3-astra"}}]
    lines += [{"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": t}}} for t in totals]
    path = Path(folder) / "rollout-x.jsonl"
    path.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    return path


class CodexUsage(unittest.TestCase):
    def test_last_running_total_is_priced_with_cached_input_at_the_read_rate(self):
        usage = {"input_tokens": 1_000_000, "cached_input_tokens": 800_000, "output_tokens": 100_000}
        with tempfile.TemporaryDirectory() as folder:
            early = dict(usage, input_tokens=10, cached_input_tokens=0, output_tokens=1)
            path = rollout(folder, r"C:\work\t3-outcomes\runs\a01_median__astra-medium", [early, usage])
            task, label, model, got = usage_cost.codex_run(path)
        self.assertEqual((task, label, model), ("a01_median", "astra-medium", "gpt-6.3-astra"))
        # 200k fresh input at $8/M, 800k cached at $0.4/M, 100k output at $40/M = 1.6 + 0.32 + 4.0
        self.assertAlmostEqual(usage_cost.codex_usd(model, got), 5.92, places=6)

    def test_a_rollout_outside_the_grid_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = rollout(folder, r"C:\work\somewhere-else", [{"input_tokens": 5, "cached_input_tokens": 0, "output_tokens": 1}])
            self.assertIsNone(usage_cost.codex_run(path))


class ObservedRates(unittest.TestCase):
    def rows(self, tags):
        rows = []
        for i, tag in enumerate(tags):
            rows.append({"t": i, "model": "claude-opus-5-5", "tier": "hard", "effort": "medium", "thread": f"t{i}"})
            rows.append({"t": i, "thread": f"t{i}", "outcome": tag})
        rows.append({"t": 99, "model": "claude-opus-5-5", "effort": "medium", "thread": "untagged"})
        return "".join(json.dumps(r) + "\n" for r in rows)

    def test_fail_and_rework_count_as_failures_and_untagged_threads_are_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            log.write_text(self.rows(["pass"] * 7 + ["fail", "rework", "pass"]) , encoding="utf-8")
            self.assertEqual(costs.observed_failure_rates(log, min_n=10), {"claude-opus-5-5|medium": 0.2})

    def test_too_few_tagged_threads_leave_the_grid_rate_in_charge(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.jsonl"
            log.write_text(self.rows(["fail"] * 5), encoding="utf-8")
            self.assertEqual(costs.observed_failure_rates(log, min_n=30), {})
        self.assertEqual(costs.observed_failure_rates("/no/such/file"), {})


if __name__ == "__main__":
    unittest.main()
