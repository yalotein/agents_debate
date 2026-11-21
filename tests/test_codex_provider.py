"""Behavioral tests for the local Codex CLI adapter."""

import textwrap
import time

from agents_debate.providers.codex_provider import CodexProvider


def _fake_codex(tmp_path, body):
    cli = tmp_path / "codex-fake"
    cli.write_text("#!/usr/bin/env python3\n" + textwrap.dedent(body), encoding="utf-8")
    cli.chmod(0o755)
    return cli


def test_codex_is_off_unless_enabled(tmp_path, monkeypatch):
    monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    marker = tmp_path / "ran"
    cli = _fake_codex(tmp_path, f"open({str(marker)!r}, 'w').write('ran')\n")
    provider = CodexProvider(codex_path=str(cli), timeout=10)

    result = provider.call_agent("Speak")
    ready, reason = provider.readiness()

    assert result.success is False and "AD_ENABLE_CODEX=1" in result.error
    assert ready is False and "AD_ENABLE_CODEX=1" in reason
    assert not marker.exists()
    provider.cleanup()


def test_codex_timeout_fires_when_child_never_reads_stdin(tmp_path, monkeypatch):
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    cli = _fake_codex(tmp_path, "import time\ntime.sleep(60)\n")
    provider = CodexProvider(codex_path=str(cli), timeout=1)

    started = time.monotonic()
    result = provider.call_agent("x" * (1024 * 1024))

    assert time.monotonic() - started < 6
    assert result.success is False
    assert result.error == "Execution timeout (exceeded 1 seconds)"
    provider.cleanup()


def test_codex_cli_call_passes_prompt_and_returns_final_message(tmp_path, monkeypatch):
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    cli = tmp_path / "codex-fake"
    cli.write_text(
        textwrap.dedent("""\
            #!/usr/bin/env python3
            import json, pathlib, sys
            args = sys.argv[1:]
            assert '--search' in args
            prompt = sys.stdin.read()
            output = pathlib.Path(args[args.index('--output-last-message') + 1])
            output.write_text(prompt, encoding='utf-8')
            print(json.dumps({'type': 'thread.started', 'thread_id': 'thread-test'}))
            print(json.dumps({'type': 'turn.completed'}))
            """),
        encoding="utf-8",
    )
    cli.chmod(0o755)

    provider = CodexProvider(codex_path=str(cli), model="gpt-5", timeout=10)
    result = provider.call_agent("Speak", system_prompt="Be concise")

    assert result.success is True
    assert "SYSTEM INSTRUCTIONS:\nBe concise" in result.result
    assert "Speak" in result.result
    assert result.session_id == "thread-test"
    assert result.num_turns == 1
    assert result.metadata["provider"] == "codex"
    provider.cleanup()


def test_codex_cli_uses_only_local_runtime_auth_environment(monkeypatch):
    from agents_debate.providers.codex_provider import _codex_child_environment

    monkeypatch.setenv("CODEX_HOME", "/tmp/codex-home")
    monkeypatch.setenv("OPENAI_API_KEY", "cli-auth-fallback")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-leak")
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    env = _codex_child_environment()

    assert env["NO_PROXY"] == "localhost,127.0.0.1"
    assert env["CODEX_HOME"] == "/tmp/codex-home"
    assert env["OPENAI_API_KEY"] == "cli-auth-fallback"
    assert "ANTHROPIC_API_KEY" not in env


def test_codex_search_can_be_disabled_without_changing_read_only_sandbox(tmp_path, monkeypatch):
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    cli = tmp_path / "codex-fake"
    cli.write_text(
        textwrap.dedent("""\
            #!/usr/bin/env python3
            import json, pathlib, sys
            args = sys.argv[1:]
            output = pathlib.Path(args[args.index('--output-last-message') + 1])
            output.write_text(str('--search' in args) + '|' + str('web_search="disabled"' in args), encoding='utf-8')
            print(json.dumps({'type': 'turn.completed'}))
            """),
        encoding="utf-8",
    )
    cli.chmod(0o755)
    provider = CodexProvider(codex_path=str(cli), web_search=False, timeout=10)

    result = provider.call_agent("Answer from the supplied context only.")

    assert result.success is True
    assert result.result == "False|True"
    assert provider.sandbox == "read-only"
    assert provider.supports_web_research() is False
    provider.cleanup()


def test_feishu_provider_agent_selects_codex_with_live_search_by_default():
    from agents_debate.agents.feishu_provider_agent import FeishuProviderAgent

    agent = FeishuProviderAgent(
        name="CodexDebater",
        feishu_provider=object(),
        chat_id="test-chat",
        provider_type="codex",
    )

    assert agent.provider.get_name() == "Codex CLI"
    assert agent.provider.get_available_tools() == ["WebSearch"]
    assert agent.provider.supports_web_research() is True
    agent.provider.cleanup()


def test_feishu_codex_search_can_be_disabled():
    from agents_debate.agents.feishu_provider_agent import FeishuProviderAgent

    agent = FeishuProviderAgent(
        name="CodexDebater",
        feishu_provider=object(),
        chat_id="test-chat",
        provider_type="codex",
        provider_config={"web_search": False},
    )

    instruction = agent._build_instruction(
        "Topic", "", "", 1, research_available=agent.provider.supports_web_research()
    )
    system_prompt = agent._build_system_prompt(
        search_enabled=agent.provider.supports_web_research()
    )
    assert "No live web search tool is enabled" in instruction
    assert "Do not claim to have searched" in instruction
    assert "Use live search tools" not in system_prompt
    agent.provider.cleanup()


def test_provider_agent_prompt_matches_codex_search_capability():
    from agents_debate.agents.provider_agent import ProviderAgent

    provider = CodexProvider(web_search=False)
    agent = ProviderAgent("CodexDebater", "Analyst", provider=provider)
    instruction = agent._build_instruction(
        "Topic", "", "", current_round=1, current_stage="opening"
    )
    system_prompt = agent._build_system_prompt()

    assert "No live WebSearch tool is enabled" in instruction
    assert "Do not claim to have searched" in instruction
    assert "Use your available read-only search tools" not in system_prompt
    provider.cleanup()
