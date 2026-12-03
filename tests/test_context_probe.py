import unittest
from context_probe import probe


class ProbeTests(unittest.TestCase):
    def test_probe_keeps_only_the_old_failure_with_compact_policy(self):
        for case in ["old_failure", "old_success"]:
            for policy in ["window", "compact"]:
                result = probe(case, policy, "fake", lambda *_: ('{"id":"unknown"}', {}))
                self.assertEqual(result["id_visible"], case == "old_failure" and policy == "compact")
                self.assertFalse(result["matches"])
