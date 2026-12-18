import json, os, re, sys, tempfile, unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "distill"))
sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
os.environ.setdefault("T3_ROUTER_CACHE", tempfile.mkdtemp(prefix="t3-router-tests-"))
import build_dataset, fit_heads, wsp, t3route


def prefix_in(path):
    return re.search(r'^PREFIX = "(.*)"$', (ROOT / path).read_text(), re.M).group(1)


class Consistency(unittest.TestCase):
    def test_instruction_prefix_is_identical_everywhere(self):
        # A different prefix in training and in the router would silently change every embedding.
        shipped = t3route.PREFIX.replace("\n", "\\n")
        self.assertEqual(prefix_in("distill/lora_finetune.py"), shipped)
        self.assertEqual(wsp.PREFIX.replace("\n", "\\n"), shipped)

    def test_skill_and_scripts_the_docs_name_exist(self):
        for path in ("distill/distill.sh", "distill/install-skill.sh", "skills/specialize-open-weight-model/SKILL.md",
                     "distill/colab_runner.py", "distill/parity.py", "distill/export_gguf.py", "SPECS.md", "AGENTS.md"):
            self.assertTrue((ROOT / path).exists(), path)


class Rollback(unittest.TestCase):
    def test_cpu_float32_edit_preserves_original_storage_contents(self):
        try:
            import torch
        except ImportError:
            self.skipTest("requires PyTorch")
        model = torch.nn.Module()
        model.layers = torch.nn.ModuleList([torch.nn.Linear(2, 1, bias=False)])
        with torch.no_grad():
            model.layers[0].weight.copy_(torch.tensor([[1., 2.]]))
        with tempfile.TemporaryDirectory() as folder:
            arena = wsp.Arena(wsp.TorchAdapter(model), 2, folder)
            arena.edit("layers.0.weight", np.array([[3., 4.]]))
            self.assertEqual(arena.diff()["layers.0.weight"]["changed"], 2)
            arena.rollback()
            self.assertEqual(model.layers[0].weight.tolist(), [[1., 2.]])


class Dataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool, cls.sealed, cls.order, cls.dropped = build_dataset.build()

    def test_sealed_prompts_never_reach_the_pool(self):
        sealed = {build_dataset.norm(r["prompt"]) for r in self.sealed}
        self.assertFalse(sealed & {build_dataset.norm(r["prompt"]) for r in self.pool})
        self.assertTrue(any("sealed holdout" in d["why"] for d in self.dropped))

    def test_a_group_never_spans_two_folds(self):
        folds = {}
        for r in self.pool:
            folds.setdefault(r["group"], set()).add(r["fold"])
        self.assertTrue(all(len(f) == 1 for f in folds.values()))

    def test_related_tasks_share_a_group_and_unrelated_do_not(self):
        self.assertEqual(build_dataset.group_of("a01_median"), build_dataset.group_of("b01_median"))
        self.assertEqual(build_dataset.group_of("a07_invoice_rounding"), build_dataset.group_of("c10_coupons"))
        self.assertNotEqual(build_dataset.group_of("a01_median"), build_dataset.group_of("a02_chunk"))

    def test_excluded_tasks_are_dropped_with_the_reason(self):
        ids = {d["id"]: d["why"] for d in self.dropped}
        self.assertIn("excluded", ids["b08_invoice_money"])
        self.assertNotIn("b08_invoice_money", {r["id"] for r in self.pool})

    def test_outcome_rows_carry_one_result_per_setting(self):
        rows = [r for r in self.pool if r["source"] == "outcomes"]
        self.assertTrue(rows)
        self.assertTrue(all(set(r["passes"]) == set(self.order) for r in rows))


class Heads(unittest.TestCase):
    def test_auc_on_worked_examples(self):
        self.assertEqual(fit_heads.auc([1, 2, 3, 4], [0, 0, 1, 1]), 1.0)
        self.assertEqual(fit_heads.auc([4, 3, 2, 1], [0, 0, 1, 1]), 0.0)
        self.assertEqual(fit_heads.auc([1, 1, 1, 1], [0, 1, 0, 1]), 0.5)

    def test_ridge_separates_three_planted_classes(self):
        rng = np.random.default_rng(1)
        centres = np.eye(3) * 3
        y = np.repeat(np.arange(3), 30)
        X = centres[y] + rng.normal(size=(90, 3)) * 0.3
        pred = fit_heads.ridge_predict(fit_heads.ridge_fit(X, y, 3), X)
        self.assertGreater((pred == y).mean(), 0.95)

    def rows(self, n, labels):
        return [{"source": "outcomes", "prompt": "p" * (10 + i), "fold": i % 5, "cheap_passes": bool(labels[i])}
                for i in range(n)]

    def test_constant_label_is_skipped_not_scored(self):
        rows = self.rows(40, [1] * 39 + [0])
        out = fit_heads.cheap_ok_task(rows, np.random.default_rng(0).normal(size=(40, 4)), 5)
        self.assertIn("skipped", out)

    def test_random_features_do_not_beat_the_controls(self):
        rng = np.random.default_rng(2)
        labels = rng.integers(0, 2, 60)
        out = fit_heads.cheap_ok_task(self.rows(60, labels), rng.normal(size=(60, 8)), 5, shuffles=60)
        self.assertFalse(out["beats_all_controls"], out)

    def test_a_planted_signal_beats_the_controls(self):
        rng = np.random.default_rng(3)
        labels = rng.integers(0, 2, 80)
        X = rng.normal(size=(80, 8)); X[:, 0] += labels * 3
        out = fit_heads.cheap_ok_task(self.rows(80, labels), X, 5, shuffles=60)
        self.assertTrue(out["beats_all_controls"], out)


class WeightEdit(unittest.TestCase):
    def test_arena_rules(self):
        wsp.selftest()

    def test_rank1_edit_widens_the_class_gap_by_the_stated_amount(self):
        rng = np.random.default_rng(4)
        W = rng.normal(size=(6, 10))
        a = rng.normal(size=(40, 10)); b = rng.normal(size=(40, 10)) + 2.0
        out_a, out_b = a @ W.T, b @ W.T
        new_w, info = wsp.rank1_direction_edit(W, a, b, out_a, out_b, strength=0.5)
        du = out_b.mean(0) - out_a.mean(0); u = du / np.linalg.norm(du)
        gap = lambda w: float(((b @ w.T).mean(0) - (a @ w.T).mean(0)) @ u)
        self.assertAlmostEqual(gap(new_w) / gap(W), 1.5, places=6)
        self.assertEqual(int(np.linalg.matrix_rank(new_w - W)), 1)


if __name__ == "__main__":
    unittest.main()
