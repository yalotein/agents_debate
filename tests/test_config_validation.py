import pytest
from pydantic import ValidationError

from agents_debate.core.config import AgentConfig, DebateConfig, WorkspaceConfig


def test_debate_config_generates_names_for_blank_agent_names():
    config = DebateConfig(
        topic="  topic  ",
        agents=[AgentConfig(), AgentConfig(name=" ")],
    )

    assert config.topic == "topic"
    assert [agent.name for agent in config.agents] == ["Agent_1", "Agent_2"]


@pytest.mark.parametrize("topic", ["", "   ", "\n\t"])
def test_debate_config_rejects_empty_topic(topic):
    with pytest.raises(ValidationError, match="topic must not be empty"):
        DebateConfig(topic=topic)


@pytest.mark.parametrize(
    "names",
    [
        ["Alice", "Alice"],
        ["Alice", " alice "],
        ["Agent_2", ""],
    ],
)
def test_debate_config_rejects_ambiguous_agent_names(names):
    with pytest.raises(ValidationError, match="agent names must be unique"):
        DebateConfig(topic="topic", agents=[AgentConfig(name=name) for name in names])


def test_debate_config_bounds_agent_count():
    with pytest.raises(ValidationError, match="at most 6 participants"):
        DebateConfig(topic="topic", agents=[AgentConfig(name=f"Agent {i}") for i in range(7)])


def test_debate_config_bounds_topic_and_agent_prompts():
    with pytest.raises(ValidationError):
        DebateConfig(topic="x" * 2_001)
    with pytest.raises(ValidationError):
        AgentConfig(system_prompt="x" * 12_001)
    with pytest.raises(ValidationError):
        DebateConfig(topic="topic", timeout=601)


def test_workspace_config_bounds_collection_and_item_sizes():
    with pytest.raises(ValidationError):
        WorkspaceConfig(background_docs=["doc"] * 21)
    with pytest.raises(ValidationError):
        WorkspaceConfig(background_docs=["x" * 40_001])
    with pytest.raises(ValidationError):
        WorkspaceConfig(reference_links=["https://example.com/" + "x" * 2_048])


def test_cli_does_not_print_secret_from_configuration_validation_error(monkeypatch, capsys, caplog):
    import logging
    import sys

    from agents_debate import cli

    secret = "CONFIG_SECRET_CANARY_8bda7d64"
    with pytest.raises(ValidationError) as captured_error:
        DebateConfig(topic="topic", description=secret + ("x" * 10_000))

    monkeypatch.setattr(sys, "argv", ["agents-debate", "topic"])
    monkeypatch.setattr(cli, "check_environment", lambda *_: True)

    def raise_configuration_error(*_args):
        raise captured_error.value

    monkeypatch.setattr(cli, "quick_debate", raise_configuration_error)
    monkeypatch.setattr(cli, "console", type("Console", (), {"print": lambda *_a, **_k: None})())

    with caplog.at_level(logging.ERROR, logger=cli.__name__), pytest.raises(SystemExit):
        cli.quick_mode()

    captured_output = capsys.readouterr()
    output = captured_output.out + captured_output.err + caplog.text
    assert secret not in output
    assert "Run failed; see sanitized application logs" in output


@pytest.mark.parametrize("entrypoint", ["interactive", "demo"])
def test_cli_entrypoints_sanitize_configuration_errors(monkeypatch, capsys, caplog, entrypoint):
    import logging
    from types import SimpleNamespace

    from agents_debate import cli

    secret = f"{entrypoint.upper()}_CONFIG_SECRET_CANARY"
    with pytest.raises(ValidationError) as captured_error:
        DebateConfig(topic="topic", description=secret + ("x" * 10_000))

    monkeypatch.setattr(cli, "print_banner", lambda: None)
    monkeypatch.setattr(cli, "check_environment", lambda *_: True)
    monkeypatch.setattr(cli, "console", SimpleNamespace(print=lambda *_a, **_k: None))
    monkeypatch.setattr(
        cli,
        "quick_debate",
        lambda *_a, **_k: (_ for _ in ()).throw(captured_error.value),
    )

    if entrypoint == "interactive":
        inputs = iter(["topic", "", "", ""])
        monkeypatch.setattr(
            cli,
            "console",
            SimpleNamespace(print=lambda *_a, **_k: None, input=lambda *_a: next(inputs)),
        )

        class BrokenOrchestrator:
            def __init__(self, **_kwargs):
                pass

            def setup(self, _config):
                raise captured_error.value

        monkeypatch.setattr(cli, "DebateOrchestrator", BrokenOrchestrator)
        with pytest.raises(SystemExit) as exit_info:
            cli.interactive_mode()
        assert exit_info.value.code == 1
    else:
        inputs = iter(["1"])
        monkeypatch.setattr(
            cli,
            "console",
            SimpleNamespace(print=lambda *_a, **_k: None, input=lambda *_a: next(inputs)),
        )
        with pytest.raises(SystemExit) as exit_info:
            cli.demo_mode()
        assert exit_info.value.code == 1

    captured = capsys.readouterr()
    with caplog.at_level(logging.ERROR, logger=cli.__name__):
        output = captured.out + captured.err + caplog.text
    assert secret not in output
    assert "Run failed;" in output
