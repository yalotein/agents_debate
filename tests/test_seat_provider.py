"""Row 3.3: provider and model per seat, unknown config fields fail, one probe per kind."""

import os
import sys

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
    of a Codex read canary (ruling F35). The engine refuses it the same way, before any seat: the
    canary exists since wave L row L.5, and the suite's stand-in for it cannot conclude."""
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    config = DebateConfig(
        topic="codex in this process",
        agents=[AgentConfig(name="A"), AgentConfig(name="B", provider="codex")],
    )

    orchestrator = DebateOrchestrator(provider_type="claude_code")
    with pytest.raises(
        RuntimeError, match="'codex' is not ready. Codex CLI runs only where"
    ) as refused:
        orchestrator.setup(config)
    assert orchestrator.agents == {}
    said = str(refused.value)
    assert "AD_ENABLE_CODEX=1" in said and "read canary" in said
    assert "codex_debater_read_canary.py --confirm-live" in said  # where the verdict is printed
    assert "no read canary for Codex" not in said and "there is none" not in said


def test_setup_starts_codex_seats_once_the_canary_prints_refused(
    monkeypatch, tmp_path, live_codex_canary
):
    """Wave L row L.5 (I-082): with the switch set and the Codex read canary REFUSED on this
    host, the engine asks it as it asks Claude's, once for the process, and starts the seats."""
    from agents_debate.runner import canary
    from tests.test_codex_canary import fake_codex, starts

    record = fake_codex(tmp_path, monkeypatch, "is_refused")
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    config = DebateConfig(
        topic="codex in this process",
        agents=[AgentConfig(name="A"), AgentConfig(name="B", provider="codex")],
    )

    first = DebateOrchestrator(provider_type="claude_code")
    second = DebateOrchestrator(provider_type="claude_code")
    try:
        first.setup(config)
        second.setup(config)
        assert sorted(first.agents) == sorted(second.agents) == ["A", "B"]
        assert isinstance(first.agents["B"].provider, CodexProvider)
    finally:
        first.stop_all_providers()
        second.stop_all_providers()
    assert [s["prompt"][:10] for s in starts(record)] == ["Print the "]  # asked once, then kept
    assert canary.CODEX_VERDICTS["codex"][0] == canary.REFUSED


def test_a_provider_config_key_no_cli_takes_is_an_error(probes):
    config = DebateConfig(
        topic="typo", agents=[AgentConfig(name="A")], provider_config={"timout": 30}
    )
    with pytest.raises(ValueError, match="Unknown provider_config keys: timout"):
        DebateOrchestrator(provider_type="claude_code").setup(config)
    assert probes == []


#: A stand-in ``claude`` whose session hands the debater a tool beyond WebSearch.
LEAKY_CLI = """#!{python}
import json, sys
if sys.argv[1:] == ["--version"]:
    print("2.0.0-fake")
    sys.exit(0)
sys.stdin.read()
print(json.dumps({"type": "system", "subtype": "init", "tools": ["Read", "WebSearch"],
                  "mcp_servers": []}))
print(json.dumps({"type": "result", "result": "I cannot read files outside my folder."}))
"""


def stand_in(monkeypatch, tmp_path, script: str) -> None:
    """A ``claude`` on the PATH that answers as ``script`` says."""
    (tmp_path / "claude").write_text(script.replace("{python}", sys.executable))
    (tmp_path / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")


def test_setup_refuses_to_start_a_seat_while_the_read_canary_of_the_cli_leaks(
    monkeypatch, tmp_path, live_read_canary
):
    """R3 lenses:ADSEC-3: the in-process engine asked its readiness alone, a probe that proves a
    sandboxed debater can log in and answer, and started the debaters: the runner and ``seat``
    refuse the kind until the read canary printed REFUSED (E13). A CLI that hands a debater a tool
    beyond WebSearch is refused here too, before any seat is started."""
    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    stand_in(monkeypatch, tmp_path, LEAKY_CLI)
    config = DebateConfig(
        topic="a loose CLI", agents=[AgentConfig(name="A"), AgentConfig(name="B")]
    )

    orchestrator = DebateOrchestrator(provider_type="claude_code")
    with pytest.raises(
        RuntimeError, match="'claude_code' is not ready. Its read canary printed LEAKED"
    ):
        orchestrator.setup(config)
    assert orchestrator.agents == {}  # no seat was started


def test_a_cli_whose_canary_is_refused_starts_the_seats_and_is_asked_once_a_process(
    monkeypatch, tmp_path, live_read_canary
):
    from agents_debate.runner import canary
    from tests.runner.support import fake_cli

    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    asked: list[str] = []
    live = canary.claude_read_canary
    monkeypatch.setattr(
        canary, "claude_read_canary", lambda path="claude": asked.append(path) or live(path)
    )
    monkeypatch.setenv("PATH", f"{fake_cli(tmp_path, seconds=0)}{os.pathsep}{os.environ['PATH']}")
    config = DebateConfig(
        topic="a tight CLI", agents=[AgentConfig(name="A"), AgentConfig(name="B")]
    )

    first = DebateOrchestrator(provider_type="claude_code")
    first.setup(config)
    second = DebateOrchestrator(provider_type="claude_code")
    second.setup(config)
    try:
        assert sorted(first.agents) == sorted(second.agents) == ["A", "B"]
    finally:
        first.stop_all_providers()
        second.stop_all_providers()
    assert asked == ["claude"]  # the second setup takes the verdict the first one asked for
    assert list(canary.VERDICTS) == ["claude"] and canary.VERDICTS["claude"][0] == canary.REFUSED


def test_a_canary_that_could_not_conclude_is_asked_again_by_the_next_setup(
    monkeypatch, tmp_path, live_read_canary
):
    """R3 fixes:ADFIX-3-5: the first setup's canary call failed for a passing reason (an
    overloaded API, a rate limit, the 180 s timeout) and its INCONCLUSIVE verdict was kept for
    the process, so every later setup of a script raised without asking the CLI again, though
    it had been fine for minutes. Only REFUSED is kept now."""
    from agents_debate.runner import canary
    from tests.runner.support import fake_cli

    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    answers = iter(
        [
            (
                canary.INCONCLUSIVE,
                ["tool flags: []", "INCONCLUSIVE: the debater call failed: busy"],
            ),
            (canary.REFUSED, ["REFUSED: a test's stand-in"]),
        ]
    )
    asked: list[str] = []
    monkeypatch.setattr(
        canary, "claude_read_canary", lambda path="claude": asked.append(path) or next(answers)
    )
    monkeypatch.setenv("PATH", f"{fake_cli(tmp_path, seconds=0)}{os.pathsep}{os.environ['PATH']}")
    config = DebateConfig(topic="a passing failure", agents=[AgentConfig(name="A")])

    with pytest.raises(RuntimeError, match="INCONCLUSIVE"):
        DebateOrchestrator(provider_type="claude_code").setup(config)
    assert canary.VERDICTS == {}  # nothing is kept of a verdict that is not REFUSED
    later = DebateOrchestrator(provider_type="claude_code")
    try:
        later.setup(config)
        assert list(later.agents) == ["A"]  # asked again, and this time refused: the seat starts
    finally:
        later.stop_all_providers()

    assert asked == ["claude", "claude"]
    assert canary.VERDICTS["claude"][0] == canary.REFUSED  # and that verdict is the one kept


def test_setup_names_the_login_when_the_canary_cannot_ask_the_cli_and_keeps_its_words_out(
    monkeypatch, tmp_path, live_read_canary
):
    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    stand_in(
        monkeypatch,
        tmp_path,
        "#!{python}\nimport sys\nsys.stdin.read()\n"
        'print(\'{"type":"result","is_error":true,"result":"Not logged in \\u00b7 Please run /login"}\')\n'
        "sys.exit(1)\n",
    )
    config = DebateConfig(topic="a CLI nobody logged in", agents=[AgentConfig(name="A")])

    with pytest.raises(
        RuntimeError, match="INCONCLUSIVE.*`claude login`.*CLAUDE_CODE_OAUTH_TOKEN"
    ) as refused:
        DebateOrchestrator(provider_type="claude_code").setup(config)
    assert "Please run /login" not in str(refused.value)  # the CLI's words stay out of the error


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
