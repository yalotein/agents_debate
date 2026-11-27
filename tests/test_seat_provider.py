"""Row 3.3: provider and model per seat, unknown config fields fail, one probe per kind."""

import pytest
from pydantic import ValidationError

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    TerminationConfig,
    WorkspaceConfig,
)
from agents_debate.engine import DebateOrchestrator
from agents_debate.providers import ClaudeCodeProvider, CodexProvider


@pytest.mark.parametrize(
    "build",
    [
        lambda: AgentConfig(name="A", provder="codex"),
        lambda: DebateConfig(topic="t", flow_control={}),
        lambda: TerminationConfig(max_round=3),
        lambda: WorkspaceConfig(docs=[]),
        lambda: AgentConfig(provider="gpt"),
    ],
)
def test_unknown_or_invalid_config_fields_are_an_error(build):
    with pytest.raises(ValidationError):
        build()


@pytest.fixture
def probes(monkeypatch):
    calls = []

    def ready(self):
        calls.append(type(self).__name__)
        return True, "ready"

    monkeypatch.setattr(ClaudeCodeProvider, "readiness", ready)
    monkeypatch.setattr(CodexProvider, "readiness", ready)
    return calls


def test_each_seat_runs_its_own_cli_and_model_and_each_kind_is_probed_once(probes):
    config = DebateConfig(
        topic="mixed seats",
        agents=[
            AgentConfig(name="A"),
            AgentConfig(name="B", provider="codex", model="gpt-seat"),
            AgentConfig(name="C", provider="codex"),
            AgentConfig(name="D", provider="claude_code", model="haiku"),
        ],
        provider_config={"model": "sonnet", "timeout": 200},
    )
    orchestrator = DebateOrchestrator(provider_type="claude_code")
    orchestrator.setup(config)
    try:
        assert sorted(probes) == ["ClaudeCodeProvider", "CodexProvider"]
        seats = {name: agent.provider for name, agent in orchestrator.agents.items()}
        assert isinstance(seats["A"], ClaudeCodeProvider) and seats["A"].model == "sonnet"
        assert isinstance(seats["B"], CodexProvider) and seats["B"].model == "gpt-seat"
        # The shared model is a Claude Code model; the Codex seat uses its CLI default.
        assert isinstance(seats["C"], CodexProvider) and seats["C"].model is None
        assert seats["C"].timeout == 200
        assert isinstance(seats["D"], ClaudeCodeProvider) and seats["D"].model == "haiku"
        # The judge stays on the debate's own CLI.
        assert isinstance(orchestrator.judge_provider, ClaudeCodeProvider)
    finally:
        orchestrator.stop_all_providers()


def test_a_seat_kind_that_is_not_ready_stops_setup_before_any_seat(monkeypatch, probes):
    monkeypatch.setattr(CodexProvider, "readiness", lambda self: (False, "not logged in"))
    config = DebateConfig(
        topic="codex seat down",
        agents=[AgentConfig(name="A"), AgentConfig(name="B", provider="codex")],
    )
    orchestrator = DebateOrchestrator(provider_type="claude_code")
    with pytest.raises(RuntimeError, match="'codex' is not ready.*Codex CLI"):
        orchestrator.setup(config)
    assert orchestrator.agents == {}
    assert probes == ["ClaudeCodeProvider"]


def test_setup_refuses_a_codex_seat_with_the_switch_set_as_the_runner_does(monkeypatch):
    """R2 lenses:ADSEC-2, TRUTH-2, CRITIC-2: the in-process engine started Codex debaters on
    AD_ENABLE_CODEX=1 alone while the service, the runner and ``seat`` refused the kind for want
    of a Codex read canary (ruling F35). The engine refuses it the same way, before any seat."""
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    config = DebateConfig(
        topic="codex in this process",
        agents=[AgentConfig(name="A"), AgentConfig(name="B", provider="codex")],
    )

    orchestrator = DebateOrchestrator(provider_type="claude_code")
    with pytest.raises(RuntimeError, match="'codex' is not ready.*no read canary for Codex"):
        orchestrator.setup(config)
    assert orchestrator.agents == {}


def test_a_provider_config_key_no_cli_takes_is_an_error(probes):
    config = DebateConfig(
        topic="typo", agents=[AgentConfig(name="A")], provider_config={"timout": 30}
    )
    with pytest.raises(ValueError, match="Unknown provider_config keys: timout"):
        DebateOrchestrator(provider_type="claude_code").setup(config)
    assert probes == []


def test_prebuilt_cli_seats_still_get_the_judge_and_the_probe(probes):
    """F1: the Feishu bots are prebuilt seats on a real CLI; they need a judge."""

    class Seat:
        def __init__(self, name):
            self.name, self.provider = name, CodexProvider()

    config = DebateConfig(
        topic="feishu room",
        agents=[AgentConfig(name="A"), AgentConfig(name="B")],
        provider_config={"model": "gpt-shared"},
    )
    orchestrator = DebateOrchestrator(provider_type="codex")
    orchestrator.setup(config, prebuilt_agents={n: Seat(n) for n in ("A", "B")})
    try:
        assert probes == ["CodexProvider"]
        judge = orchestrator.judge_provider
        assert isinstance(judge, CodexProvider) and judge.model == "gpt-shared"
        assert judge.web_search is False
    finally:
        orchestrator.stop_all_providers()


@pytest.mark.parametrize(
    "key, value",
    [
        ("claude_path", "/tmp/evil"),
        ("codex_path", "/tmp/evil"),
        ("permission_mode", "bypassPermissions"),
        ("disallowed_tools", []),
        ("allowed_tools", ["Bash"]),
        ("sandbox", "danger-full-access"),
    ],
)
def test_a_debate_config_cannot_choose_the_binary_tools_or_permissions(probes, key, value):
    """Reviewer F11: only model, web_search and timeout come from a debate config."""
    config = DebateConfig(topic="t", agents=[AgentConfig(name="A")], provider_config={key: value})
    with pytest.raises(ValueError, match=f"Unknown provider_config keys: {key}"):
        DebateOrchestrator(provider_type="claude_code").setup(config)
    assert probes == []


@pytest.mark.parametrize(
    "key, value",
    [("allowed_tools", ["Bash"]), ("disallowed_tools", []),
     ("permission_mode", "bypassPermissions"), ("claude_path", "/tmp/evil")],
)  # fmt: skip
def test_a_python_caller_cannot_choose_the_binary_tools_or_permissions(key, value):
    """NEW-142: the factory and create_provider_agent apply the same allow list (F11)."""
    from agents_debate.agents import create_provider_agent
    from agents_debate.providers import create_provider

    with pytest.raises(ValueError, match=f"Unknown provider_config keys: {key}"):
        create_provider_agent("A", "p", provider_config={key: value})
    with pytest.raises(ValueError, match=f"Unknown provider_config keys: {key}"):
        create_provider("claude_code", **{key: value})
    assert create_provider_agent("A", "p", provider_config={"timeout": 30}).provider.timeout == 30


def test_a_claude_seat_that_is_not_ready_names_the_logins_a_debater_reads(monkeypatch, probes):
    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (False, "not logged in"))
    config = DebateConfig(
        topic="claude down", agents=[AgentConfig(name="A"), AgentConfig(name="B")]
    )
    orchestrator = DebateOrchestrator(provider_type="claude_code")
    with pytest.raises(RuntimeError) as raised:
        orchestrator.setup(config)
    assert "CLAUDE_CODE_OAUTH_TOKEN" in str(raised.value)
    assert "auth status" not in str(raised.value)  # it reads settings a debater never loads


def test_the_judge_takes_the_judge_seat_model_the_runner_hands_it(probes):
    """R1 lenses:ADENG-1: the runner's config carries no shared model, so the judge CLI started
    with none while the debaters ran theirs, and the result then named the judge seat's model."""
    config = DebateConfig(
        topic="a stronger judge",
        agents=[AgentConfig(name="A", model="haiku"), AgentConfig(name="B", model="haiku")],
        provider_config={"timeout": 180},
    )

    seated = DebateOrchestrator(provider_type="claude_code")
    seated.judge_seat = True
    seated.setup(config, judge_model="opus")
    try:
        assert seated.judge_provider.model == "opus"
        assert [a.provider.model for a in seated.agents.values()] == ["haiku", "haiku"]
    finally:
        seated.stop_all_providers()

    default = DebateOrchestrator(provider_type="claude_code")
    default.judge_seat = True
    default.setup(config)  # no model asked of the judge: the CLI's own default
    try:
        assert default.judge_provider.model is None
    finally:
        default.stop_all_providers()


@pytest.mark.parametrize("name", ["Human", "system", "Moderator", "JUDGE"])
def test_an_agent_takes_no_name_the_engine_writes_its_own_lines_under(name):
    """R1 lenses:ADENG-6: the room's notes, the engine's notices and the verdict are transcript
    lines named Human, System, Moderator and Judge; an agent with such a name has its turns
    passed over as if those lines were speeches of its own."""
    with pytest.raises(ValidationError, match="the engine writes"):
        DebateConfig(topic="taken", agents=[AgentConfig(name=name), AgentConfig(name="A")])
