import unittest

from replay import deduplicate_observation, message_bytes, replay


class ReplayTests(unittest.TestCase):
    def test_window_evicts_whole_round_after_next_reply(self):
        roles = ["system", "user", "assistant", "tool", "tool", "assistant", "tool", "assistant"]
        messages = [dict(role=role, content="x") for role in roles]
        rows = replay(messages, 1)
        self.assertEqual([r["full_bytes"] for r in rows], [2, 5, 7])
        self.assertEqual([r["window_bytes"] for r in rows], [2, 5, 4])
        self.assertEqual(rows, replay(messages + [dict(role="exit")], 1))

    def test_native_and_exported_calls_agree_on_utf8_bytes(self):
        native = {"function": {"name": "read", "arguments": '{"p":"文"}'}}
        exported = {"function": "read", "arguments": {"p": "文"}}
        for call in [native, exported]:
            self.assertEqual(message_bytes({"tool_calls": [call], "extra": "ignored"}),
                             len('read{"p":"文"}'.encode()))

    def test_exact_repeat_preserves_original_and_changed_content(self):
        seen = {}
        original = {"role": "tool", "content": "A" * 100, "tool_call_id": "one"}
        repeat = {**original, "tool_call_id": "two"}
        changed = {**original, "content": "A" * 99 + "B"}
        self.assertIs(deduplicate_observation(original, 4, seen), original)
        reduced = deduplicate_observation(repeat, 8, seen)
        self.assertIn("message 4 ", reduced["content"])
        self.assertEqual(reduced["tool_call_id"], "two")
        self.assertEqual(repeat["content"], original["content"])
        self.assertIs(deduplicate_observation(changed, 10, seen), changed)

    def test_unsupported_followup_is_reported(self):
        with self.assertRaises(ValueError):
            replay([dict(role=r, content="x") for r in ["system", "user", "assistant", "user"]], 1)
