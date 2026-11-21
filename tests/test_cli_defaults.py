"""CLI seat defaults follow the debate language; the wizard reads ai/human strictly.

F9: English role literals overrode DebateConfig's language-aware default.
F12: an empty fourth wizard field made the seat human.
"""

from types import SimpleNamespace

import pytest

from agents_debate import cli
from agents_debate.engine import run
from agents_debate.i18n import tr

ZH_TOPIC = "是否应该推行四天工作制"
ZH_ROLE = tr("prompt.default_role", "zh")


@pytest.fixture
def configs(monkeypatch):
    """Capture the DebateConfig each entry point builds; run nothing."""
    seen = []

    class Orchestrator:
        def __init__(self, **_kwargs):
            pass

        def setup(self, config):
            seen.append(config)

        def run_debate(self):
            return {"success": True, "conclusion": "fixture"}

    monkeypatch.setattr(run, "DebateOrchestrator", Orchestrator)
    monkeypatch.setattr(cli, "DebateOrchestrator", Orchestrator)
    monkeypatch.setattr(cli, "check_environment", lambda *_: True)
    monkeypatch.setattr(cli, "print_banner", lambda: None)
    monkeypatch.setattr(cli, "print_success", lambda *_a: None)
    monkeypatch.setattr(cli, "print_warning", lambda *_a: None)
    return seen


def roles(config):
    return {agent.name: (agent.role, agent.is_human) for agent in config.agents}


def test_quick_seats_without_a_role_get_the_zh_default(monkeypatch, configs):
    monkeypatch.setattr(cli, "console", SimpleNamespace(print=lambda *_a, **_k: None))
    args = cli.build_parser().parse_args(
        [ZH_TOPIC, "-a", "A:support", "B:oppose:", "-H", "Me:neutral"]
    )
    cli.quick_mode(args)
    assert roles(configs[0]) == {
        "A": (ZH_ROLE, False),
        "B": (ZH_ROLE, False),
        "Me": (ZH_ROLE, True),
    }


def test_quick_debate_default_seats_take_the_zh_default(configs):
    run.quick_debate(ZH_TOPIC)
    assert {role for role, _ in roles(configs[0]).values()} == {ZH_ROLE}


def test_wizard_rejects_an_empty_ai_or_human_field(monkeypatch, configs):
    inputs = iter(
        [ZH_TOPIC, "", "Alice,support,Analyst,", "Alice,support,Analyst,ai", "Bob,oppose", "", "1"]
    )
    monkeypatch.setattr(
        cli,
        "console",
        SimpleNamespace(print=lambda *_a, **_k: None, input=lambda *_a: next(inputs)),
    )
    monkeypatch.setattr(cli.sys, "stdin", SimpleNamespace(isatty=lambda: False))
    cli.interactive_mode()
    assert roles(configs[0]) == {"Alice": ("Analyst", False), "Bob": (ZH_ROLE, False)}
