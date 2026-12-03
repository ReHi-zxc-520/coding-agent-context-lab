"""mini-SWE-agent 2.1.0 adapter for text-based tool-calling models."""
from minisweagent.agents.default import DefaultAgent

from policies import select_history


class ContextModel:
    """Filter only the input to query; delegate upstream formatting and accounting."""

    def __init__(self, model, policy, keep):
        self.model = model
        self.policy = policy
        self.keep = keep

    def query(self, messages, **kwargs):
        return self.model.query(select_history(messages, self.policy, self.keep), **kwargs)

    def serialize(self):
        data = self.model.serialize()
        return {**data, "context_policy": {"name": self.policy, "keep": self.keep}}

    def __getattr__(self, name):
        return getattr(self.model, name)


class ContextAgent(DefaultAgent):
    def __init__(self, model, env, *, policy="full", keep=3, **kwargs):
        super().__init__(ContextModel(model, policy, keep), env, **kwargs)
