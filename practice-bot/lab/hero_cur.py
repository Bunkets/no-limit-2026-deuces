"""Hero wrapper for the CURRENT bot (ROOT/bot/agent.py), for use as an arena
spec: {"cls": "hero_cur.Hero", "params": {"base": "aggressive", ...overrides}}."""
import importlib.util, os
import zoo  # registers the stand-in SDK
from zoo import fake_sdk

_spec = importlib.util.spec_from_file_location(
    "agent_cur", os.path.join(zoo.HERE, "..", "bot", "agent.py"))
cur = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cur)
_BASE = {s.name: s for s in cur.STYLES}


class Hero(fake_sdk.Agent):
    def __init__(self, params):
        params = dict(params)
        base = _BASE[params.pop("base", "baseline")]
        self.style = cur._derive(base, "custom", **params) if params else base

    def act(self, state, memory):
        return cur.act_with_style(state, memory, self.style)
