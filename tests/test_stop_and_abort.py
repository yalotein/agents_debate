"""Provider shutdown and abort-path export.

Two gaps from review 2026-10-04:

- H-31/M-05: nothing killed debater CLI subprocesses when the host process
  got SIGTERM (Ctrl-C, docker stop); scratch dirs also accumulated forever.
- M-08: when the debate graph crashed mid-run, nothing was exported — the
  transcript written so far was lost.
"""

import json
from pathlib import Path
from types import SimpleNamespace

from agents_debate.core.config import DebateConfig
from agents_debate.core.state import create_initial_state, create_message
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider


class TestProviderCleanup:
    def test_cleanup_removes_scratch_dir(self):
        provider = ClaudeCodeProvider()
        workdir = Path(provider._work_dir(None))  # creates the scratch dir
        assert workdir.exists()
        provider.cleanup()
        assert not workdir.exists()
        assert provider._scratch_dir is None

    def test_cleanup_without_scratch_dir_is_safe(self):
        provider = ClaudeCodeProvider()
        provider.cleanup()  # must not raise
        assert provider._scratch_dir is None


class FakeProvider:
    def __init__(self):
        self.cleaned = 0

    def get_name(self):
        return "fake"

    def call_agent(self, *args, **kwargs):
        raise NotImplementedError

    def is_available(self):
        return True

    def cleanup(self):
        self.cleaned += 1


class FakeAgent:
    def __init__(self, provider):
        self.name = "Fake"
        self.provider = provider


class TestStopAllProviders:
    def test_cleanup_called_on_each_provider_agent(self):
        orchestrator = DebateOrchestrator()
        p1, p2 = FakeProvider(), FakeProvider()
        orchestrator.agents = {
            "A": FakeAgent(p1),
            "B": FakeAgent(p2),
            "Human": object(),  # agents without .provider are skipped
        }
        orchestrator.stop_all_providers()
        assert p1.cleaned == 1
        assert p2.cleaned == 1


class CrashGraph:
    """Stands in for a compiled LangGraph that dies mid-run."""

    def __init__(self, values):
        self.values = values

    def invoke(self, state, config=None):
        raise RuntimeError("mid-debate crash")

    def get_state(self, config):
        return SimpleNamespace(values=self.values)


class TestAbortPathExport:
    def make_orchestrator(self, tmp_path, monkeypatch):
        # Exports are anchored at the repo root by default; point them at a
        # tmp dir via the env override instead of chdir.
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        orchestrator = DebateOrchestrator(config=DebateConfig(topic="abort export"))
        partial = create_initial_state(
            topic="abort export",
            agents=[{"name": "A", "stance": "neutral"}],
            config={},
        )
        partial["messages"] = [
            create_message(agent_name="A", content="partial speech", state=partial)
        ]
        orchestrator.graph = CrashGraph(partial)
        return orchestrator

    def test_crash_still_exports_partial_state(self, tmp_path, monkeypatch):
        orchestrator = self.make_orchestrator(tmp_path, monkeypatch)
        result = orchestrator.run_debate()

        assert result["success"] is False
        assert "mid-debate crash" in result["error"]
        assert result["export_path"], "crash path exported nothing"
        exported = json.loads(Path(result["export_path"]).read_text())
        contents = json.dumps(exported)
        assert "partial speech" in contents

    def test_crash_export_is_tagged_aborted(self, tmp_path, monkeypatch):
        # A crash-path export must be distinguishable from a completed
        # debate's archive: filename and metadata both say aborted.
        orchestrator = self.make_orchestrator(tmp_path, monkeypatch)
        result = orchestrator.run_debate()

        assert "aborted" in Path(result["export_path"]).name
        exported = json.loads(Path(result["export_path"]).read_text())
        assert exported["metadata"]["status"] == "aborted"

    def test_normal_export_is_not_tagged_aborted(self, tmp_path):
        from agents_debate.utils.export import DebateExporter

        state = create_initial_state(
            topic="clean debate", agents=[{"name": "A", "stance": "neutral"}], config={}
        )
        state["messages"] = [create_message(agent_name="A", content="done speech", state=state)]
        path = DebateExporter.export_to_json(state, output_path=str(tmp_path / "clean.json"))
        assert "aborted" not in Path(path).name
        exported = json.loads(Path(path).read_text())
        assert exported["metadata"]["status"] == "completed"

    def test_providers_stopped_even_after_crash(self, tmp_path, monkeypatch):
        orchestrator = self.make_orchestrator(tmp_path, monkeypatch)
        provider = FakeProvider()
        orchestrator.agents = {"A": FakeAgent(provider)}
        orchestrator.run_debate()
        assert provider.cleaned == 1


class TestSignalReapers:
    def test_orchestrators_register_themselves(self):
        orchestrator = DebateOrchestrator()
        from agents_debate import orchestrator as orch_module

        assert orchestrator in orch_module._LIVE_ORCHESTRATORS

    def test_reaper_cleans_all_live_providers(self):
        from agents_debate import orchestrator as orch_module

        provider = FakeProvider()
        orchestrator = DebateOrchestrator()
        orchestrator.agents = {"A": FakeAgent(provider)}
        # _cleanup_all_providers is what handlers call; _reap_providers
        # itself re-raises the signal, which would kill this test process.
        orch_module._cleanup_all_providers()
        assert provider.cleaned == 1

    def test_install_reapers_registers_handlers(self, monkeypatch):
        import signal as signal_module

        from agents_debate import orchestrator as orch_module

        before_term = signal_module.getsignal(signal_module.SIGTERM)
        before_int = signal_module.getsignal(signal_module.SIGINT)
        try:
            orch_module.install_signal_reapers()
            assert signal_module.getsignal(signal_module.SIGTERM) is orch_module._reap_providers
            assert signal_module.getsignal(signal_module.SIGINT) is orch_module._reap_providers
        finally:
            signal_module.signal(signal_module.SIGTERM, before_term)
            signal_module.signal(signal_module.SIGINT, before_int)
