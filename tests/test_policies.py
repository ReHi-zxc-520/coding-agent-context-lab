import copy
import unittest

from policies import select_history
from replay import message_bytes, replay


def conversation(outputs):
    history = [{"role": "system", "content": "instructions"}, {"role": "user", "content": "task"}]
    for action, body in enumerate(outputs, 1):
        history.extend([{"role": "assistant", "content": str(action)},
                        {"role": "tool", "content": body}])
    return history


class PolicyTests(unittest.TestCase):
    def test_compact_retains_latest_failure_with_its_call(self):
        logs = conversation(["Exit code: 1", "ok", "Exit code: 2", "ok again", "done"])
        visible = select_history(logs, "compact", keep=1)
        self.assertEqual(visible, logs[:2] + logs[6:8] + logs[-2:])
        self.assertEqual(select_history(logs[:8], "compact", 1), logs[:2] + logs[6:8])

    def test_failed_tool_request_can_arrive_as_simulator_feedback(self):
        logs = conversation(["ok", "done", "more"])
        logs[3] = {"role": "user", "content": "Tool call error:\n\n<error>\nmissing tool"}
        self.assertEqual(select_history(logs, "compact", 1), logs[:4] + logs[-2:])
        self.assertEqual(len(replay(logs, 1, include_compact=True)), 3)

    def test_multiple_tool_results_stay_with_their_call(self):
        logs = conversation(["first", "last"])
        logs.insert(4, {"role": "tool", "content": "test failed", "exit_code": 1})
        self.assertEqual(select_history(logs, "compact", 1), logs)

    def test_request_projection_and_replay_agree_at_every_step(self):
        logs = conversation(["A" * 70, "Exit code: 1", "A" * 70, "B" * 70, "done"])
        original = copy.deepcopy(logs)
        for i, row in enumerate(replay(logs, 1, include_compact=True)):
            prefix = logs[:2 + 2 * i]
            for policy in ("full", "window", "dedup", "compact"):
                actual = sum(map(message_bytes, select_history(prefix, policy, 1)))
                self.assertEqual(actual, row[f"{policy}_bytes"])
        self.assertEqual(logs, original)
