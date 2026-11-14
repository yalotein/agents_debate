"""A03: demo mode must disclose and dispatch a real provider-backed debate."""

from types import SimpleNamespace

import pytest

from agents_debate import cli
from agents_debate import orchestrator as orchestrator_module


def test_demo_discloses_live_provider_quota_before_running_real_debate(monkeypatch):
    events = []
    choices = iter(["2"])
    monkeypatch.setattr(cli, "print_banner", lambda: None)
    monkeypatch.setattr(cli, "check_environment", lambda *_args: True)
    monkeypatch.setattr(cli, "print_warning", lambda message: events.append(("warning", message)))
    monkeypatch.setattr(cli, "print_success", lambda message: events.append(("success", message)))
    monkeypatch.setattr(
        cli,
        "console",
        SimpleNamespace(
            print=lambda message="": events.append(("print", str(message))),
            input=lambda _prompt="": next(choices),
        ),
    )

    def run_debate(topic, *args, **kwargs):
        events.append(("debate", topic, args, kwargs))
        return {"success": True}

    monkeypatch.setattr(cli, "quick_debate", run_debate)

    cli.demo_mode()

    warning_index = next(i for i, event in enumerate(events) if event[0] == "warning")
    debate_index = next(i for i, event in enumerate(events) if event[0] == "debate")
    warning = events[warning_index][1].lower()
    assert "real cli-backed debate" in warning
    assert "authenticated provider account's quota" in warning
    assert "depends on the provider and debate settings" in warning
    assert warning_index < debate_index
    assert events[debate_index] == (
        "debate",
        "Will AI replace human jobs?",
        (),
        {
            "max_rounds": 5,
            "provider_type": "claude_code",
            "provider_config": {"web_search": True},
        },
    )


def test_demo_refuses_to_run_when_claude_preflight_fails(monkeypatch):
    monkeypatch.setattr(cli, "print_banner", lambda: None)
    monkeypatch.setattr(cli.console, "input", lambda _prompt: "1")
    monkeypatch.setattr(cli, "check_environment", lambda *_args: False)
    monkeypatch.setattr(cli, "print_error", lambda _message: None)
    monkeypatch.setattr(cli, "quick_debate", lambda *_a, **_k: pytest.fail("must not run"))

    with pytest.raises(SystemExit) as exit_info:
        cli.demo_mode()

    assert exit_info.value.code == 1


def test_demo_quick_debate_defaults_to_real_claude_provider_path(monkeypatch):
    captured = {}

    def fake_setup(instance, config):
        captured["provider_options"] = {
            "use_provider_agent": instance.use_provider_agent,
            "provider_type": instance.provider_type,
        }
        captured["config"] = config

    monkeypatch.setattr(orchestrator_module.DebateOrchestrator, "setup", fake_setup)
    monkeypatch.setattr(
        orchestrator_module.DebateOrchestrator, "run_debate", lambda _instance: {"success": True}
    )

    result = orchestrator_module.quick_debate("A demo topic", max_rounds=5)

    assert result["success"] is True
    assert captured["provider_options"]["use_provider_agent"] is True
    assert captured["provider_options"]["provider_type"] == "claude_code"
    assert len(captured["config"].agents) == 3
    assert captured["config"].termination.max_rounds == 5
