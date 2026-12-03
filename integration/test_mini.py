"""Run with mini-SWE-agent==2.1.0 installed and the project root on PYTHONPATH."""
import unittest
from unittest.mock import Mock

from minisweagent.agents import get_agent
from minisweagent.models.test_models import DeterministicToolcallModel, make_toolcall_output


class AdapterTest(unittest.TestCase):
    def test_default_agent_steps_use_projected_history_and_save_all_observations(self):
        for policy, expected in (("window", 4), ("compact", 6), ("full", 8), ("dedup", 8)):
            with self.subTest(policy=policy):
                steps = []
                for i in range(4):
                    action = {"tool_call_id": str(i), "command": "read"}
                    tool = {"id": str(i), "type": "function", "function": {"name": "bash", "arguments": "{}"}}
                    steps.append(make_toolcall_output("read", [tool], [action]))
                model = DeterministicToolcallModel(outputs=steps)
                model.query = Mock(wraps=model.query)
                env = Mock()
                env.execute.side_effect = [{"returncode": code, "exception_info": "", "output": "sample" * 20}
                                           for code in [1, 0, 0, 0]]
                env.serialize.return_value = {}
                env.get_template_vars.return_value = {}
                agent = get_agent(model, env, {"agent_class": "mini_adapter.ContextAgent",
                                  "policy": policy, "keep": 1, "cost_limit": 0,
                                  "system_template": "instruction", "instance_template": "{{task}}"})
                agent.add_messages({"role": "system", "content": "instruction"},
                                   {"role": "user", "content": "task"})
                for _ in steps:
                    agent.step()
                sent = model.query.call_args.args[0]
                self.assertEqual(len(sent), expected)
                saved = agent.serialize()
                self.assertEqual(len(saved["messages"]), 10)
                self.assertEqual(saved["context_policy"], {"name": policy, "keep": 1})
                if policy == "dedup":
                    self.assertIn("Same tool output", sent[-1]["content"])
                    self.assertNotIn("Same tool output", saved["messages"][-1]["content"])
