import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for folder in ("distill", "evals/outcomes", "harness/skill/t3-router"):
    sys.path.insert(0, str(ROOT / folder))
import model_first, model_loop, t3route
import repositories, repository_loop
import numpy as np


class RepositoryRouting(unittest.TestCase):
    def test_solver_strengths_reverse_for_opposite_training_evidence(self):
        flags = np.array([repository_loop.traits(p) for p in
                          ("Fix broken transaction", "Implement client API")])
        self.assertEqual(flags[:, list(repository_loop.TRAITS).index("persistence")].tolist(), [1, 0])
        targets = np.array([[1., -1.], [-1., 1.]])
        for sign in (1, -1):
            residual, adjustment, _ = repository_loop.strengths(flags, targets*sign, flags)
            self.assertGreater(sign*adjustment[0, 0], 0)
            self.assertLess(sign*adjustment[1, 0], 0)
            np.testing.assert_allclose(residual + adjustment, targets*sign)

    def test_recorded_repository_predictions_against_paired_grades(self):
        folder = ROOT / "evals/results/routing"
        grades = json.loads((folder / "grades.json").read_text())
        self.assertEqual(len(grades), 152)
        self.assertEqual(sum(any(r["passes"].values()) for r in grades.values()), 125)
        for name in ("embedding", "hybrid", "profiles"):
            report = json.loads((folder / (name + ".json")).read_text())
            for trial in report["history"] + report["controls"]:
                choices = trial["choices"]
                self.assertEqual(choices.keys(), grades.keys())
                self.assertEqual(sum(grades[k]["passes"][m] for k,m in choices.items()), trial["solved"])

    def test_length_distinguishes_identical_embeddings_only_when_enabled(self):
        x = np.ones((2, 2))
        y = np.eye(2)
        self.assertEqual(repository_loop.choose(x, y, x).tolist(), [0, 0])
        lengths = (np.log1p([10, 1000]), np.log1p([800, 15]))
        self.assertEqual(repository_loop.choose(x, y, x, lengths).tolist(), [1, 0])

    def test_cross_benchmark_repository_overlap_and_ungraded_results(self):
        tasks = [dict(task_id=str(i), original_task_id=name, bench="old112" if i == 0 else "featurebench",
                      prompt="task") for i, name in enumerate(
                          ["org__lib-123", "org__lib.abcdef.test.lv1", "other__lib-2"])]
        grades = [dict(task_id=t["task_id"], model=m, resolved="0",
                       graded="0" if t == tasks[2] and m == repositories.MODELS[0] else "1")
                  for t in tasks for m in repositories.MODELS]
        rows = repositories.paired(tasks, grades)
        self.assertEqual([r["id"] for r in rows], ["0", "1"])
        self.assertEqual(rows[0]["fold"], rows[1]["fold"])
        self.assertEqual(rows[0]["group"], "org__lib")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            repositories.paired(tasks, grades + grades[:1])

    def test_distinct_solver_preferences_despite_equal_difficulty(self):
        x = np.array([[1., 0.], [0., 1.]])
        outcomes = np.array([[0., 1., 0.], [1., 0., 0.]])
        self.assertEqual(repository_loop.choose(x, outcomes, x[::-1]).tolist(), [0, 1])


class ModelFirst(unittest.TestCase):
    def test_scenarios(self):
        for name, prompt, tier, exclude, expected, effort in json.loads(
                (ROOT / "evals/outcomes/scenarios.json").read_text()):
            aliases = t3route.ROUTES["aliases"]
            with self.subTest(name=name), patch.dict(t3route.ROUTES, exclude=[aliases[m] for m in exclude], cost_aware=False), \
                    patch.object(t3route, "classify", return_value=(tier, [])):
                if expected is None:
                    with self.assertRaisesRegex(ValueError, "below risk floor"):
                        t3route.decide(prompt)
                else:
                    route = t3route.decide(prompt)
                    self.assertEqual((route["model"], route["effort"]), (aliases[expected], effort))

    def test_missing_is_neither_failure_nor_rescue(self):
        rows = [{"a": False, "b": True}, {"a": True, "b": False}, {"b": True}, {"a": False}]
        self.assertEqual(model_first.paired(rows, "a", "b"),
                         dict(n=2, both=0, rescued=1, lost=1, neither=0))

    def test_recorded_model_switches_that_more_effort_missed(self):
        tasks = model_first.outcomes()
        for task, first, alternate in [("c09_user_migration", "sonnet", "astra"),
                                       ("d06_slug_registry", "astra", "sonnet")]:
            row = tasks[task]
            self.assertFalse(row[first+"-medium"])
            self.assertFalse(row[first+"-high"])
            self.assertTrue(row[alternate+"-medium"])

    def test_stop_at_first_tie_or_loss(self):
        for last in (7, 8):
            trials = iter(dict(method=str(i), solved=n) for i,n in enumerate([6, 8, last, 10]))
            history, best = model_loop.search(trials)
            self.assertEqual((best, len(history), next(trials)["solved"]), ("1", 3, 10))
