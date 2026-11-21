"""User-path polish: quick_start env honoring + GUI browser-locale default (plan M5.4).

- examples/quick_start.py hardwired MINIMAX as the moderator/judge LLM, so
  MODERATOR_LLM_* env vars were ignored and the script could not run without
  a MINIMAX key. Flow control must honor MODERATOR_LLM_* first.
- The GUI defaulted to Chinese for every visitor; the default language now
  derives from the browser locale, falling back to the old default (Chinese)
  when the locale is missing or maps to neither language.
"""

import importlib.util
import os
from pathlib import Path

import pytest

from agents_debate.providers.base import AgentProvider


@pytest.fixture(scope="module")
def quick_start():
    """Import examples/quick_start.py without mutating the process environment."""
    path = Path(__file__).resolve().parents[1] / "examples" / "quick_start.py"
    spec = importlib.util.spec_from_file_location("quick_start_example", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def gui():
    """Import gui/app.py without running streamlit (bare mode tolerates it)."""
    app_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
    spec = importlib.util.spec_from_file_location("agents_debate_gui_app_polish_test", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestQuickStartEnvHonoring:
    def test_bilingual_quick_start_documents_optional_flow_control_fallback(self):
        root = Path(__file__).resolve().parents[1]
        english = (root / "README.md").read_text(encoding="utf-8")
        chinese = (root / "README_zh.md").read_text(encoding="utf-8")

        # Without the flow-control LLM: heuristic early stop; the judge runs on the CLI
        # and an unreadable verdict is reported as "no synthesis", not a template (B19).
        assert "debates use heuristic early-stop checks." in english
        assert 'the result says "no synthesis" instead of a template' in english
        assert "辩论会改用启发式提前终止判断。" in chinese
        assert "而不是使用模板" in chinese

    def test_import_does_not_load_repository_dotenv(self, monkeypatch):
        monkeypatch.delenv("MINIMAX_API_KEY", raising=False)
        path = Path(__file__).resolve().parents[1] / "examples" / "quick_start.py"
        spec = importlib.util.spec_from_file_location("quick_start_import_purity", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        assert "MINIMAX_API_KEY" not in os.environ

    def test_moderator_env_vars_take_priority(self, quick_start, monkeypatch):
        monkeypatch.setenv("MODERATOR_LLM_PROVIDER", "openrouter")
        config = quick_start.build_debate_config()
        # No provider pinned: the orchestrator reads MODERATOR_LLM_* itself
        assert config.flow_control is None
        assert config.api_key is None

    def test_without_env_keeps_legacy_minimax_default(self, quick_start, monkeypatch):
        monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
        config = quick_start.build_debate_config()
        assert config.ai_provider.value == "minimax"
        assert config.api_key is None  # no key required at build time

    def test_runs_without_any_minimax_key(self, quick_start, monkeypatch):
        monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
        monkeypatch.delenv("MINIMAX_API_KEY", raising=False)
        config = quick_start.build_debate_config()
        assert config.topic  # config builds fine with no MINIMAX key at all


class TestCliImportPurity:
    def test_import_does_not_load_repository_dotenv(self, monkeypatch):
        monkeypatch.delenv("MINIMAX_API_KEY", raising=False)
        path = Path(__file__).resolve().parents[1] / "agents_debate" / "cli.py"
        spec = importlib.util.spec_from_file_location("agents_debate_cli_import_purity", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        assert "MINIMAX_API_KEY" not in os.environ


class TestExampleImportPurity:
    @pytest.mark.parametrize(
        "script_name",
        [
            "check_feishu_api.py",
            "check_messages.py",
            "quick_check.py",
            "demo_structured_output.py",
            "demo_all_bots.py",
            "demo_moderator_feishu.py",
            "feishu_simple_test.py",
            "run_longpoll_debug.py",
            "simple_monitor.py",
            "verify_memory_integration.py",
            "debug_feishu_debate.py",
            "demo_feishu_provider_agent.py",
            "demo_mention_interrupt_live.py",
            "run_feishu_hitl_test.py",
            "demo_biotech_feishu.py",
            "demo_debate_simple.py",
            "demo_kimi_k3_debate.py",
            "demo_kimi_k3_feishu.py",
            "feishu_debate.py",
            "feishu_debate_config.py",
        ],
    )
    def test_import_does_not_load_dotenv_or_call_feishu(self, monkeypatch, capsys, script_name):
        import dotenv
        import requests

        env_names = (
            "FEISHU_APP_ID_1",
            "FEISHU_APP_SECRET_1",
            "FEISHU_GROUP_CHAT_ID",
            "MINIMAX_API_KEY",
            "OPENROUTER_API_KEY",
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "AI_PROVIDER",
            "AGENTS_MEMORY_DSN",
        )
        for name in env_names:
            monkeypatch.delenv(name, raising=False)

        def reject_request(*args, **kwargs):
            raise AssertionError("import must not make a Feishu request")

        monkeypatch.setattr(requests, "post", reject_request)
        monkeypatch.setattr(requests, "get", reject_request)
        monkeypatch.setattr(dotenv, "load_dotenv", lambda *_args, **_kwargs: None)

        path = Path(__file__).resolve().parents[1] / "examples" / script_name
        spec = importlib.util.spec_from_file_location(f"{script_name}_import_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        assert callable(module.main)
        assert capsys.readouterr().out == ""

        # Do not read the developer's real .env or contact Feishu in this test.
        if hasattr(module, "load_dotenv"):
            monkeypatch.setattr(module, "load_dotenv", lambda *_args, **_kwargs: None)
        result = (
            module.main([])
            if script_name
            in (
                "demo_all_bots.py",
                "demo_moderator_feishu.py",
                "feishu_simple_test.py",
                "simple_monitor.py",
                "verify_memory_integration.py",
                "debug_feishu_debate.py",
                "demo_feishu_provider_agent.py",
                "demo_mention_interrupt_live.py",
                "run_feishu_hitl_test.py",
                "demo_biotech_feishu.py",
                "demo_debate_simple.py",
                "demo_kimi_k3_debate.py",
                "demo_kimi_k3_feishu.py",
                "feishu_debate.py",
                "feishu_debate_config.py",
            )
            else module.main()
        )
        assert result == 2
        assert not any(name in os.environ for name in env_names)
        output = capsys.readouterr().out
        assert any(
            message in output
            for message in (
                "Missing required environment variables",
                "缺少必要环境变量",
                "MINIMAX_API_KEY is required",
                "--confirm-live",
                "No message sent",
                "--confirm-live",
                "未启动监控",
            )
        )
        if script_name == "verify_memory_integration.py":
            monkeypatch.setattr(module, "load_dotenv", lambda *_args, **_kwargs: None)
            assert module.main(["--confirm-live"]) == 2
            assert "Set AGENTS_MEMORY_DSN" in capsys.readouterr().out
        if script_name == "simple_monitor.py":
            assert module.main(["--confirm-live"]) == 2
            assert "Missing required environment variables" in capsys.readouterr().out
        if script_name == "debug_feishu_debate.py":
            assert module.main(["--confirm-live"]) == 2
            assert "Missing required configuration" in capsys.readouterr().out


class TestLoggingExampleImportPurity:
    def test_import_keeps_output_streams_and_does_not_spawn_child(
        self, monkeypatch, capsys, tmp_path
    ):
        import subprocess
        import sys

        original_stdout = sys.stdout
        original_stderr = sys.stderr
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda *_args, **_kwargs: pytest.fail("import must not spawn the poller"),
        )
        path = Path(__file__).resolve().parents[1] / "examples" / "run_with_logs.py"
        spec = importlib.util.spec_from_file_location("run_with_logs_import_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        assert sys.stdout is original_stdout
        assert sys.stderr is original_stderr
        assert capsys.readouterr().out == ""

        log_path = tmp_path / "poller.log"

        def fake_run(command, *, stdout, stderr, check):
            assert command[-2].endswith("run_longpoll_debug.py")
            assert command[-1] == "--confirm-live"
            assert stderr == subprocess.STDOUT
            assert check is False
            stdout.write("fake child output\n")
            return subprocess.CompletedProcess(command, 0)

        monkeypatch.setattr(subprocess, "run", fake_run)
        assert module.main(["--log-file", str(log_path), "--confirm-live"]) == 0
        assert log_path.read_text(encoding="utf-8") == "fake child output\n"
        assert sys.stdout is original_stdout

    @pytest.mark.parametrize(
        "script_name",
        ["feishu_simple_test.py", "demo_all_bots.py", "demo_moderator_feishu.py"],
    )
    def test_feishu_message_examples_require_explicit_confirmation(
        self, monkeypatch, capsys, script_name
    ):
        import dotenv
        import requests

        monkeypatch.setattr(dotenv, "load_dotenv", lambda *_args, **_kwargs: None)
        monkeypatch.setattr(
            requests,
            "post",
            lambda *_args, **_kwargs: pytest.fail("no request expected without --confirm-send"),
        )
        monkeypatch.setenv("FEISHU_APP_ID_1", "test-app")
        monkeypatch.setenv("FEISHU_APP_SECRET_1", "test-secret")
        monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "test-chat")

        path = Path(__file__).resolve().parents[1] / "examples" / script_name
        spec = importlib.util.spec_from_file_location(f"{script_name}_confirmation_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        monkeypatch.setattr(module, "load_dotenv", lambda *_args, **_kwargs: None)

        assert module.main([]) == 2
        assert "No message sent" in capsys.readouterr().out


class TestGuiBrowserLocaleDefault:
    def test_chinese_locale_maps_to_chinese(self, gui):
        assert gui._default_language("zh-CN") == "中文"
        assert gui._default_language("zh_TW") == "中文"

    def test_english_locale_maps_to_english(self, gui):
        assert gui._default_language("en-US") == "English"
        assert gui._default_language("EN-gb") == "English"

    def test_missing_or_other_locale_falls_back_to_current_default(self, gui):
        assert gui._default_language(None) == "中文"
        assert gui._default_language("") == "中文"
        assert gui._default_language("fr-FR") == "中文"

    def test_browser_locale_reader_never_crashes_outside_script_run(self, gui):
        # Bare import context: no script run, so this must return None (or a
        # string), never raise — the default language must stay derivable.
        assert gui._browser_locale() is None or isinstance(gui._browser_locale(), str)


class TestResearchReportsPrintGatedToLegacyPath:
    """M5.4 (L-16): the research-reports print must only fire where it is true.

    `enable_research` changes behavior only for legacy LLM agents; on the
    provider path the CLI's own tool list decides what gets searched, so
    announcing "agents will research before speaking" there was a lie.
    """

    class AvailableProvider(AgentProvider):
        def get_name(self):
            return "fake"

        def call_agent(self, *args, **kwargs):
            raise NotImplementedError

        def is_available(self):
            return True

    def test_provider_path_does_not_announce_research(self, monkeypatch, capsys):
        from agents_debate.core.config import AgentConfig, DebateConfig
        from agents_debate.orchestrator import DebateOrchestrator

        monkeypatch.setattr(
            "agents_debate.orchestrator.create_provider",
            lambda provider_type, **kwargs: self.AvailableProvider(),
        )
        config = DebateConfig(
            topic="research gating", agents=[AgentConfig(name="A")], enable_research=True
        )
        orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")
        orchestrator.setup(config)

        assert "Research reports enabled" not in capsys.readouterr().out

    def test_legacy_path_still_announces_research(self, monkeypatch, capsys):
        from agents_debate.core.config import AgentConfig, DebateConfig
        from agents_debate.orchestrator import DebateOrchestrator

        monkeypatch.setattr(
            "agents_debate.orchestrator.create_llm_client", lambda **kwargs: object()
        )
        config = DebateConfig(
            topic="research gating", agents=[AgentConfig(name="A")], enable_research=True
        )
        orchestrator = DebateOrchestrator(use_provider_agent=False)
        orchestrator.setup(config)

        assert "Research reports enabled" in capsys.readouterr().out
