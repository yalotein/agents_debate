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

    monkeypatch.setattr("agents_debate.providers.create_provider", provider_factory)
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
