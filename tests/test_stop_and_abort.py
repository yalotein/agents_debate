"""Provider shutdown and the abort path.

- H-31/M-05: nothing killed debater CLI subprocesses when the host process
  got SIGTERM (Ctrl-C, docker stop); scratch dirs also accumulated forever.
- M-08: when the debate graph crashed mid-run the transcript so far was lost;
  the result now carries it (no JSON archive is written since plan row 6.5).
"""

import os
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from agents_debate.core.config import DebateConfig
from agents_debate.core.state import create_initial_state, create_message
from agents_debate.engine import DebateOrchestrator
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from tests.runner.support import fake_cli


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
        raise RuntimeError("PRIVATE_MID_DEBATE_CRASH_CANARY")

    def get_state(self, config):
        return SimpleNamespace(values=self.values)


class TestAbortPath:
    def make_orchestrator(self):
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

    def test_crash_returns_the_partial_state_and_writes_no_file(self, tmp_path, capsys):
        orchestrator = self.make_orchestrator()
        result = orchestrator.run_debate()

        assert result["success"] is False
        assert result["status"] == "failed"
        assert result["error"] == "Debate run failed; exception details omitted"
        output = capsys.readouterr().out
        assert "PRIVATE_MID_DEBATE_CRASH_CANARY" not in output
        assert "PRIVATE_TOPIC_LOG_CANARY" not in output
        assert result["state"]["messages"][0]["content"] == "partial speech"
        assert "export_path" not in result  # row 6.5: no JSON archive

    def test_a_stop_mid_run_ends_at_the_judge_with_the_partial_transcript(self):
        class StopOnSecondAgent:
            def __init__(self, name):
                self.name = name
                self.stance = "neutral"
                self.role = "participant"
                self.provider = None

            def generate_response(self, state, memory_context=None):
                if self.name == "B":
                    orchestrator.stop.set()  # the runner's stop, mid-speech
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
        assert result["synthesis"]["reason"] == "STOPPED"
        speakers = [message["agent_name"] for message in result["state"]["messages"]]
        assert "A" in speakers
        assert "B" not in speakers
        assert not orchestrator.stop.is_set()  # cleared for the next run

    def test_provider_failure_marks_the_run_aborted(self):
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
        assert any(m["metadata"].get("speech_failed") for m in result["state"]["messages"])

    def test_providers_stopped_even_after_crash(self):
        orchestrator = self.make_orchestrator()
        provider = FakeProvider()
        orchestrator.agents = {"A": FakeAgent(provider)}
        orchestrator.run_debate()
        assert provider.cleaned == 1


def test_an_in_process_stop_kills_the_cli_child_in_flight(tmp_path, monkeypatch):
    """W6-07: orchestrator.stop set mid-speech ends the run now, not when the CLI call returns."""
    monkeypatch.setenv("PATH", f"{fake_cli(tmp_path, seconds=60)}{os.pathsep}{os.environ['PATH']}")
    config = DebateConfig(
        topic="a stop kills the speech",
        agents=[{"name": "A", "stance": "support"}, {"name": "B", "stance": "oppose"}],
    )
    orchestrator = DebateOrchestrator()
    orchestrator.setup(config)
    pids = tmp_path / "pids"
    threading.Thread(
        target=lambda: (_wait_for(pids.exists), orchestrator.stop.set()), daemon=True
    ).start()
    started = time.monotonic()
    result = orchestrator.run_debate()
    assert time.monotonic() - started < 20  # the fake speech sleeps 60 s
    assert result["status"] == "stopped"


def _wait_for(ready, seconds: float = 30) -> None:
    deadline = time.monotonic() + seconds
    while not ready() and time.monotonic() < deadline:
        time.sleep(0.05)
