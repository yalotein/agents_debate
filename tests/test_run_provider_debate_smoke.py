"""Exercise the provider-debate example without external credentials or APIs."""

import importlib.util
from pathlib import Path

from agents_debate.engine import DebateOrchestrator
from agents_debate.providers.base import AgentProvider, AgentResult

ROOT = Path(__file__).resolve().parents[1]


def _load_example():
    path = ROOT / "examples" / "run_provider_debate.py"
    spec = importlib.util.spec_from_file_location("run_provider_debate_smoke", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_run_provider_debate_completes_with_local_provider(tmp_path, monkeypatch, capsys):
    class FakeProvider(AgentProvider):
        def get_name(self):
            return "local-fixture"

        def is_available(self):
            return True

        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            return AgentResult(
                success=True,
                result="A deterministic local response with a supporting reason.",
                trajectory=[],
                metadata={},
            )

    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "archives"))
    for variable in ("MINIMAX_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(variable, raising=False)

    def provider_factory(*_args, **_kwargs):
        return FakeProvider()

    monkeypatch.setattr("agents_debate.engine.graph.create_provider", provider_factory)
    monkeypatch.setattr("agents_debate.agents.provider_agent.create_provider", provider_factory)
    monkeypatch.setattr("agents_debate.providers.ClaudeCodeProvider", FakeProvider)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_args, **_kwargs: None)

    def fast_orchestrator(**kwargs):
        return DebateOrchestrator(**kwargs)

    monkeypatch.setattr("agents_debate.engine.DebateOrchestrator", fast_orchestrator)
    module = _load_example()

    assert module.run_provider_debate(confirmed=True) == 0
    assert not (tmp_path / "archives").exists()  # row 6.5: no JSON archive is written
    output = capsys.readouterr().out
    for name in ("Dr. Economist", "Green Activist", "Tech Founder"):
        assert name in output


def test_run_provider_debate_warns_once_and_completes_without_memory_package(
    tmp_path, monkeypatch, capsys
):
    """A configured but unavailable optional memory package must not block CLI use."""
    import builtins

    class FakeProvider(AgentProvider):
        def get_name(self):
            return "local-fixture"

        def is_available(self):
            return True

        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            return AgentResult(
                success=True,
                result="A deterministic local response with a supporting reason.",
                trajectory=[],
                metadata={},
            )

    synthetic_dsn = "postgresql://synthetic:synthetic@127.0.0.1:65432/no_memory_package"
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "archives"))
    monkeypatch.setenv("AGENTS_MEMORY_DSN", synthetic_dsn)
    monkeypatch.delenv("AGENTS_MEMORY_API_KEY", raising=False)
    for variable in (
        "MINIMAX_API_KEY",
        "OPENROUTER_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
    ):
        monkeypatch.delenv(variable, raising=False)

    real_import = builtins.__import__

    def missing_memory_import(name, *args, **kwargs):
        if name.startswith("extensions.memory") or name.startswith("agents_memory"):
            raise ImportError("synthetic optional package absence")
        return real_import(name, *args, **kwargs)

    def provider_factory(*_args, **_kwargs):
        return FakeProvider()

    monkeypatch.setattr("builtins.__import__", missing_memory_import)
    monkeypatch.setattr("agents_debate.engine.graph.create_provider", provider_factory)
    monkeypatch.setattr("agents_debate.agents.provider_agent.create_provider", provider_factory)
    monkeypatch.setattr("agents_debate.providers.ClaudeCodeProvider", FakeProvider)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        "agents_debate.engine.DebateOrchestrator",
        lambda **kwargs: DebateOrchestrator(**kwargs),
    )

    module = _load_example()
    assert module.run_provider_debate(confirmed=True) == 0

    output = " ".join(capsys.readouterr().out.split())
    assert output.count("AGENTS_MEMORY_DSN is set") == 1
    assert "memory is DISABLED" in output
    assert "Install the sibling package alongside agents_debate" in output
    assert synthetic_dsn not in output

    assert not (tmp_path / "archives").exists()  # row 6.5: no JSON archive is written
