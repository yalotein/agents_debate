"""Stops that land at awkward moments, and the CLI child environment (RC-09)."""

import stat
import time

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.core.state import create_initial_state
from agents_debate.providers import claude_code_provider
from agents_debate.providers.claude_code_provider import (
    ClaudeCodeProvider,
    _claude_child_environment,
)


def test_claude_child_gets_oauth_token_config_dir_and_no_proxy(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "synthetic-oauth-token")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/tmp/claude-config")
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    monkeypatch.setenv("DATABASE_URL", "postgresql://synthetic")

    env = _claude_child_environment()

    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == "synthetic-oauth-token"
    assert env["CLAUDE_CONFIG_DIR"] == "/tmp/claude-config"
    assert env["NO_PROXY"] == "localhost,127.0.0.1"
    assert "DATABASE_URL" not in env


def test_stop_before_callbacks_are_registered_aborts_without_calling_cli(monkeypatch):
    provider = ClaudeCodeProvider(claude_path="must-not-be-invoked", timeout=1)
    monkeypatch.setattr(
        provider, "call_agent", lambda **_kw: pytest.fail("a stopped speech must not start")
    )
    agent = ProviderAgent(name="Late", persona="Debater", provider=provider)
    agent.message_gateway = MessageGateway()
    agent.message_gateway.request_stop()  # fires before generate_response registers its hook
    state = create_initial_state("stop race", agents=[{"name": "Late"}], config={})

    with pytest.raises(RuntimeError, match="speech aborted by interrupt"):
        agent.generate_response(state)


def test_timed_out_call_is_not_retried_once_stop_is_set(tmp_path, monkeypatch):
    cli = tmp_path / "claude"
    cli.write_text("#!/usr/bin/env bash\nsleep 60\n")
    cli.chmod(cli.stat().st_mode | stat.S_IXUSR)
    provider = ClaudeCodeProvider(claude_path=str(cli), timeout=1)
    # The stop lands in the gap between the timed-out attempt and the retry,
    # when there is no process for stop() to kill.
    monkeypatch.setattr(claude_code_provider, "_claude_retry_backoff", lambda _a: provider.stop())
    spawns = []
    real_popen = claude_code_provider.subprocess.Popen

    def counting_popen(*args, **kwargs):
        spawns.append(1)
        return real_popen(*args, **kwargs)

    monkeypatch.setattr(claude_code_provider.subprocess, "Popen", counting_popen)

    started = time.monotonic()
    result = provider.call_agent("speak")
    elapsed = time.monotonic() - started
    provider.cleanup()

    assert result.success is False
    assert not result.error.startswith("Execution timeout")
    assert elapsed < 2.5
    assert spawns == [1]  # the retry never started a CLI


def test_stop_at_the_moment_of_timeout_prevents_the_retry(monkeypatch):
    provider = ClaudeCodeProvider(claude_path="unused", timeout=1)
    calls = []

    def timed_out(*_args):
        calls.append(1)
        provider.stop()
        return None, "Execution timeout (exceeded 1 seconds)"

    monkeypatch.setattr(provider, "_run_cli", timed_out)
    monkeypatch.setattr(claude_code_provider, "_claude_retry_backoff", lambda _a: None)

    result = provider.call_agent("speak")

    assert result.success is False
    assert calls == [1]
