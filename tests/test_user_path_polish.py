"""User-path polish: quick_start env honoring + GUI browser-locale default (plan M5.4).

- examples/quick_start.py hardwired MINIMAX as the moderator/judge LLM, so
  MODERATOR_LLM_* env vars were ignored and the script could not run without
  a MINIMAX key. Flow control must honor MODERATOR_LLM_* first.
- The GUI defaulted to Chinese for every visitor; the default language now
  derives from the browser locale, falling back to the old default (Chinese)
  when the locale is missing or maps to neither language.
"""

import importlib.util
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def quick_start():
    """Import examples/quick_start.py as a module (import has no side effects beyond load_dotenv)."""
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

    class AvailableProvider:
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
