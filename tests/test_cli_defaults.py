"""Seat defaults follow the debate language.

F9: English role literals overrode DebateConfig's language-aware default. The old CLI modes and
their wizard are gone (row 5.6); quick_debate is the Python entry point that keeps the rule.
"""

import pytest

from agents_debate.engine import run
from agents_debate.i18n import tr

ZH_TOPIC = "是否应该推行四天工作制"
ZH_ROLE = tr("prompt.default_role", "zh")


@pytest.fixture
def configs(monkeypatch):
    """Capture the DebateConfig quick_debate builds; run nothing."""
    seen = []

    class Orchestrator:
        def __init__(self, **_kwargs):
            pass

        def setup(self, config):
            seen.append(config)

        def run_debate(self):
            return {"success": True, "conclusion": "fixture"}

    monkeypatch.setattr(run, "DebateOrchestrator", Orchestrator)
    return seen


def test_quick_debate_default_seats_take_the_zh_default(configs):
    run.quick_debate(ZH_TOPIC)
    assert {agent.role for agent in configs[0].agents} == {ZH_ROLE}
