"""A local CLI that runs out of its time fails ``AGENT_TIMEOUT`` (R1 lenses:ADENG-7).

The outcome catalogue names that code for a turn that ran past its limit, and the runner stores
a failed speech's code on its turn and its event. The Claude provider answered the child's own
sentence ("Execution timeout (exceeded 180 seconds)"); the seat keeps a code only when the whole
error is one, so the turn was stored ``AGENT_FAILED``.
"""

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.state import create_initial_state
from agents_debate.engine.speaker import create_agent_node
from agents_debate.providers import claude_code_provider
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.providers.process import TIMEOUT_ERROR, CliProcess


def provider_whose_cli_answers(answer, monkeypatch) -> ClaudeCodeProvider:
    """A Claude provider whose child answers ``answer`` instead of running, without a back-off."""
    provider = ClaudeCodeProvider(claude_path="unused", timeout=1)
    monkeypatch.setattr(provider, "_run_cli", lambda *_args: answer)
    monkeypatch.setattr(claude_code_provider, "_claude_retry_backoff", lambda _attempt: None)
    return provider


def test_a_cli_that_ran_out_of_its_time_fails_agent_timeout(monkeypatch):
    provider = provider_whose_cli_answers(
        (None, "Execution timeout (exceeded 1 seconds)"), monkeypatch
    )

    result = provider.call_agent("speak")

    assert (result.success, result.error) == (False, "AGENT_TIMEOUT")


def test_any_other_failure_keeps_its_message(monkeypatch):
    provider = provider_whose_cli_answers((None, "Claude Code CLI call stopped"), monkeypatch)

    result = provider.call_agent("speak")

    assert (result.success, result.error) == (False, "Claude Code CLI call stopped")


def test_the_seats_failed_speech_carries_the_code_the_runner_stores(monkeypatch):
    provider = provider_whose_cli_answers(
        (None, "Execution timeout (exceeded 1 seconds)"), monkeypatch
    )
    agent = ProviderAgent(name="Bo", persona="Debater", provider=provider)
    state = create_initial_state("Topic?", [{"name": "Bo"}, {"name": "Cy"}], {})

    command = create_agent_node(agent)(state)

    (failed,) = [
        m for m in command.update["messages"] if (m.get("metadata") or {}).get("speech_failed")
    ]
    assert failed["metadata"]["error_code"] == "AGENT_TIMEOUT"


def test_the_child_runner_keeps_its_own_words_for_a_call_that_ran_out_of_time(tmp_path):
    """The sentence is the runner's (``CliProcess``); the code is what the provider makes of it."""
    cli = tmp_path / "claude"
    cli.write_text("#!/usr/bin/env bash\nsleep 60\n")
    cli.chmod(cli.stat().st_mode | 0o100)
    runner = CliProcess("claude", "Claude Code CLI")
    try:
        stdout, error = runner.run([str(cli), "-p"], "", str(tmp_path), 1)
    finally:
        runner.stop()

    assert stdout is None
    assert error == f"{TIMEOUT_ERROR} (exceeded 1 seconds)"
    assert error.startswith("Execution timeout")  # what the provider and its retry look for
