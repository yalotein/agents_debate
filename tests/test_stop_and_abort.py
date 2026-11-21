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
from agents_debate.core.message_gateway import reset_message_gateway
from agents_debate.core.state import create_initial_state, create_message
from agents_debate.engine import DebateOrchestrator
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


def test_checkpoint_export_ignores_non_mapping_snapshot_values():
    orchestrator = DebateOrchestrator()
    orchestrator._debate_active = True
    orchestrator.graph = SimpleNamespace(get_state=lambda _config: SimpleNamespace(values=object()))

    assert orchestrator.export_partial_checkpoint() is None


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
        raise RuntimeError("PRIVATE_MID_DEBATE_CRASH_CANARY")

    def get_state(self, config):
        return SimpleNamespace(values=self.values)


class TestAbortPathExport:
    def make_orchestrator(self, tmp_path, monkeypatch):
        reset_message_gateway()
        # Exports are anchored at the repo root by default; point them at a
        # tmp dir via the env override instead of chdir.
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        orchestrator = DebateOrchestrator(config=DebateConfig(topic="PRIVATE_TOPIC_LOG_CANARY"))
        partial = create_initial_state(
            topic="PRIVATE_TOPIC_LOG_CANARY",
            agents=[{"name": "A", "stance": "neutral"}],
            config={},
        )
        partial["messages"] = [
            create_message(agent_name="A", content="partial speech", state=partial)
        ]
        orchestrator.graph = CrashGraph(partial)
        return orchestrator

    def test_crash_still_exports_partial_state(self, tmp_path, monkeypatch, capsys):
        orchestrator = self.make_orchestrator(tmp_path, monkeypatch)
        result = orchestrator.run_debate()

        assert result["success"] is False
        assert result["error"] == "Debate run failed; exception details omitted"
        output = capsys.readouterr().out
        assert "PRIVATE_MID_DEBATE_CRASH_CANARY" not in output
        assert "PRIVATE_TOPIC_LOG_CANARY" not in output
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

    def test_human_stop_exports_partial_archive_as_aborted(self, tmp_path, monkeypatch):
        from agents_debate.core.message_gateway import get_message_gateway

        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        reset_message_gateway()

        class StopOnSecondAgent:
            def __init__(self, name):
                self.name = name
                self.stance = "neutral"
                self.role = "participant"
                self.provider = None

            def generate_response(self, state, memory_context=None):
                if self.name == "B":
                    # A CLI or Feishu /stop reaches the running debate through
                    # the process's current gateway, which run_debate registers.
                    get_message_gateway().request_stop()
                return f"speech from {self.name}", []

        config = DebateConfig(
            topic="stop should retain partial history",
            agents=[
                {"name": "A", "stance": "neutral", "role": "participant"},
                {"name": "B", "stance": "neutral", "role": "participant"},
            ],
        )
        orchestrator = DebateOrchestrator()
        orchestrator.setup(
            config,
            prebuilt_agents={name: StopOnSecondAgent(name) for name in ("A", "B")},
        )
        result = orchestrator.run_debate()

        assert result["success"] is False
        assert result["status"] == "stopped"
        archive = json.loads(Path(result["export_path"]).read_text(encoding="utf-8"))
        assert archive["metadata"]["status"] == "aborted"
        assert "_aborted" in Path(result["export_path"]).name
        speakers = [message["agent"] for message in archive["messages"]]
        assert "A" in speakers
        assert "B" not in speakers

    def test_provider_failure_exports_partial_archive_as_aborted(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        reset_message_gateway()

        class AlwaysFailsAgent:
            name = "Broken"
            stance = "neutral"
            role = "participant"
            provider = None

            def generate_response(self, state, memory_context=None):
                raise RuntimeError("private provider failure detail")

        config = DebateConfig(
            topic="provider failure should not look completed",
            agents=[{"name": "Broken", "stance": "neutral", "role": "participant"}],
        )
        orchestrator = DebateOrchestrator()
        orchestrator.setup(config, prebuilt_agents={"Broken": AlwaysFailsAgent()})
        result = orchestrator.run_debate()

        assert result["success"] is False
        assert result["status"] == "aborted"
        archive = json.loads(Path(result["export_path"]).read_text(encoding="utf-8"))
        assert archive["metadata"]["status"] == "aborted"
        assert any("Speech failed" in message["content"] for message in archive["messages"])

    def test_providers_stopped_even_after_crash(self, tmp_path, monkeypatch):
        orchestrator = self.make_orchestrator(tmp_path, monkeypatch)
        provider = FakeProvider()
        orchestrator.agents = {"A": FakeAgent(provider)}
        orchestrator.run_debate()
        assert provider.cleaned == 1
