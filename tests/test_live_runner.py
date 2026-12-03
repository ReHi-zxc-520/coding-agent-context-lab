import json
from pathlib import Path
import unittest

from live_runner import apply_action, encode, trial


class LiveRunnerTests(unittest.TestCase):
    def test_simulated_workspace_only_accepts_unique_text_replacement(self):
        valid = {"action": "replace", "old": "hello", "new": "fixed"}
        self.assertEqual(apply_action("hello", valid), ("fixed", "Applied.", False))
        for invalid in [valid, {"action": "shell"}, "read", None, {"action": "replace", "old": ""}]:
            source, feedback, done = apply_action("hello hello", invalid)
            self.assertEqual(source, "hello hello")
            self.assertTrue(feedback.startswith("Error:"))
            self.assertFalse(done)

    def test_compact_keeps_a_rejected_edit(self):
        actions = iter([{"action": "replace", "old": "missing", "new": "x"},
                        {"action": "read"}, {"action": "submit"}])
        prompts = []

        def ask(prompt, model):
            prompts.append(json.loads(prompt))
            return encode(next(actions)), {}

        result = trial("sample", "repair", "compact", 1, "dummy", 5, ask)
        self.assertEqual(result["status"], "submitted")
        self.assertEqual(len(prompts[-1]), 6)
        self.assertTrue(prompts[-1][3]["error"])

    def test_failure_and_step_budget_are_distinct(self):
        def fail(prompt, model):
            raise RuntimeError("provider unavailable")

        self.assertEqual(trial("x", "q", "full", 1, "m", 1, fail)["status"], "provider_error")
        result = trial("x", "q", "full", 1, "m", 1, lambda *_: ("bad json", {}))
        self.assertEqual(result["status"], "step_limit")
        self.assertTrue(result["steps"][0]["error"])

    def test_published_actions_reconstruct_requests_and_source(self):
        root = Path(__file__).resolve().parents[1]
        checked = 0
        records = [p for directory in ("live", "repeat")
                   for p in (root / "experiments" / directory).glob("*/*.json")]
        for record in sorted(records):
            expected = json.loads(record.read_text())
            if expected.get("status") not in {"submitted", "step_limit"}:
                continue
            with self.subTest(record=record.relative_to(root)):
                task = root / "benchmark" / record.parent.name
                actions = iter(expected["steps"])

                def ask(prompt, model):
                    step = next(actions)
                    return encode(step["action"]), step["usage"]

                result = trial((task / "task.py").read_text(), (task / "prompt.txt").read_text().strip(),
                               expected["policy"], expected["keep"], expected["model"],
                               expected["step_limit"], ask)
                self.assertEqual(result["status"], expected["status"])
                self.assertEqual(result["steps"], expected["steps"])
                self.assertEqual(result["final_source"], expected["final_source"])
                checked += 1
        self.assertGreaterEqual(checked, 1)
