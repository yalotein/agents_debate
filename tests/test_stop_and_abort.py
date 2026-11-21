"""Provider shutdown and abort-path export.

Two gaps from review 2026-10-04:

- H-31/M-05: nothing killed debater CLI subprocesses when the host process
  got SIGTERM (Ctrl-C, docker stop); scratch dirs also accumulated forever.
- M-08: when the debate graph crashed mid-run, nothing was exported — the
  transcript written so far was lost.
"""

import importlib.util
import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from types import SimpleNamespace

from agents_debate.core.config import DebateConfig
from agents_debate.core.message_gateway import reset_message_gateway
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
        orchestrator = DebateOrchestrator(use_provider_agent=True)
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
        orchestrator = DebateOrchestrator(use_provider_agent=True)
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
            # A host/test may restore handlers after installation while the
            # one-time atexit hook remains registered. A later call must
            # reconcile the real process state instead of trusting its flag.
            signal_module.signal(signal_module.SIGTERM, before_term)
            signal_module.signal(signal_module.SIGINT, before_int)
            orch_module.install_signal_reapers()
            assert signal_module.getsignal(signal_module.SIGTERM) is orch_module._reap_providers
            assert signal_module.getsignal(signal_module.SIGINT) is orch_module._reap_providers
        finally:
            signal_module.signal(signal_module.SIGTERM, before_term)
            signal_module.signal(signal_module.SIGINT, before_int)

    def test_sigterm_exports_archive_reopenable_after_process_exit(self, tmp_path, monkeypatch):
        script = textwrap.dedent("""
            import os, signal, threading
            from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
            from agents_debate.orchestrator import DebateOrchestrator, install_signal_reapers

            class Agent:
                def __init__(self, name):
                    self.name = name
                    self.stance = "neutral"
                    self.role = "participant"
                    self.provider = None
                def generate_response(self, state, memory_context=None):
                    if self.name == "B":
                        # LangGraph saves checkpoints on a background thread
                        # (durability="async"); signal once A's speech is saved.
                        assert a_committed.wait(10), "A's checkpoint was never saved"
                        os.kill(os.getpid(), signal.SIGTERM)
                    return f"committed speech from {self.name}", []

            install_signal_reapers()
            config = DebateConfig(
                topic="signal partial archive",
                agents=[AgentConfig(name=n, role="participant") for n in ("A", "B")],
                termination=TerminationConfig(max_rounds=1),
            )
            orchestrator = DebateOrchestrator(use_provider_agent=True)
            a_committed = threading.Event()
            put = orchestrator.checkpointer.put

            def put_and_flag(config, checkpoint, *args, **kwargs):
                saved = put(config, checkpoint, *args, **kwargs)
                if "committed speech from A" in str(checkpoint["channel_values"].get("messages")):
                    a_committed.set()
                return saved

            orchestrator.checkpointer.put = put_and_flag
            orchestrator.setup(
                config, prebuilt_agents={n: Agent(n) for n in ("A", "B")}
            )
            orchestrator.run_debate()
            """)
        env = os.environ.copy()
        env["AGENTS_DEBATE_OUTPUTS_DIR"] = str(tmp_path)
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

        assert completed.returncode == -signal.SIGTERM, completed.stderr
        archives = list(tmp_path.glob("*_aborted.json"))
        assert len(archives) == 1
        archive = json.loads(archives[0].read_text(encoding="utf-8"))
        assert archive["metadata"]["status"] == "aborted"
        assert any(
            message["content"] == "committed speech from A" for message in archive["messages"]
        )
        assert not any(
            message["content"] == "committed speech from B" for message in archive["messages"]
        )

        # A fresh GUI module/process view can reopen the persisted record, but
        # it is explicitly historical/aborted rather than resumable work.
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        gui_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
        spec = importlib.util.spec_from_file_location("agents_debate_gui_after_sigterm", gui_path)
        gui = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gui)
        scanned, skipped = gui._scan_archived_debates()
        assert skipped == 0
        assert len(scanned) == 1
        assert scanned[0]["status"] == "aborted"
        assert scanned[0]["topic"] == "signal partial archive"
        reopened = gui._load_archived_result(str(archives[0]))
        assert reopened["archived"] is True
        assert reopened["status"] == "aborted"
        assert reopened["success"] is False
        assert any(
            message["content"] == "committed speech from A" for message in reopened["messages"]
        )

    def test_service_exit_exports_latest_committed_checkpoint(self, tmp_path):
        script = textwrap.dedent("""
            from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
            from agents_debate.orchestrator import DebateOrchestrator, install_signal_reapers

            class Agent:
                def __init__(self, name):
                    self.name = name
                    self.stance = "neutral"
                    self.role = "participant"
                    self.provider = None
                def generate_response(self, state, memory_context=None):
                    if self.name == "B":
                        raise SystemExit(23)
                    return f"committed speech from {self.name}", []

            install_signal_reapers()
            config = DebateConfig(
                topic="service exit partial archive",
                agents=[AgentConfig(name=n, role="participant") for n in ("A", "B")],
                termination=TerminationConfig(max_rounds=1),
            )
            orchestrator = DebateOrchestrator(use_provider_agent=True)
            orchestrator.setup(
                config, prebuilt_agents={n: Agent(n) for n in ("A", "B")}
            )
            orchestrator.run_debate()
            """)
        env = os.environ.copy()
        env["AGENTS_DEBATE_OUTPUTS_DIR"] = str(tmp_path)
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

        assert completed.returncode == 23, completed.stderr
        archives = list(tmp_path.glob("*_aborted.json"))
        assert len(archives) == 1
        archive = json.loads(archives[0].read_text(encoding="utf-8"))
        assert archive["metadata"]["status"] == "aborted"
        assert any(
            message["content"] == "committed speech from A" for message in archive["messages"]
        )
        assert not any(
            message["content"] == "committed speech from B" for message in archive["messages"]
        )

    def test_sigterm_does_not_wait_forever_for_provider_cleanup(self, tmp_path):
        script = textwrap.dedent("""
            import os, signal, threading
            from agents_debate.orchestrator import DebateOrchestrator, install_signal_reapers

            class Provider:
                def cleanup(self):
                    threading.Event().wait()

            class Agent:
                provider = Provider()

            install_signal_reapers()
            orchestrator = DebateOrchestrator()
            orchestrator.agents = {"A": Agent()}
            os.kill(os.getpid(), signal.SIGTERM)
        """)
        env = os.environ.copy()
        env["AGENTS_DEBATE_OUTPUTS_DIR"] = str(tmp_path)
        started = time.monotonic()
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        elapsed = time.monotonic() - started

        assert completed.returncode == -signal.SIGTERM, completed.stderr
        # Importing the full orchestrator can take several seconds on a
        # memory/CPU-capped acceptance runner. Cleanup itself has a shared
        # two-second deadline; retain a separate hard 8-second subprocess
        # timeout below so a stuck signal handler still fails decisively.
        assert elapsed < 7, f"SIGTERM shutdown took {elapsed:.2f}s"

    def test_atexit_does_not_wait_forever_for_checkpoint_export(self, tmp_path):
        script = textwrap.dedent("""
            import threading
            from agents_debate.orchestrator import DebateOrchestrator, install_signal_reapers

            install_signal_reapers()
            orchestrator = DebateOrchestrator()
            orchestrator._debate_active = True
            orchestrator.export_partial_checkpoint = lambda: threading.Event().wait()
            raise SystemExit(23)
        """)
        env = os.environ.copy()
        env["AGENTS_DEBATE_OUTPUTS_DIR"] = str(tmp_path)
        started = time.monotonic()
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        elapsed = time.monotonic() - started

        assert completed.returncode == 23, completed.stderr
        # Import/startup time is included in this subprocess measurement.
        # On memory/CPU-capped acceptance runners, importing the app can add
        # several seconds even though the shutdown hook itself waits only for
        # its two-second bounded cleanup deadline. The subprocess timeout
        # above remains the hard upper bound for a stuck interpreter.
        assert elapsed < 7, f"SystemExit shutdown took {elapsed:.2f}s"

    def test_shutdown_export_and_cleanup_errors_preserve_exit_status(self, tmp_path):
        script = textwrap.dedent("""
            from agents_debate.orchestrator import DebateOrchestrator, install_signal_reapers

            class Provider:
                def cleanup(self):
                    raise RuntimeError("private cleanup detail")

            class Agent:
                provider = Provider()

            install_signal_reapers()
            orchestrator = DebateOrchestrator()
            orchestrator._debate_active = True
            orchestrator.export_partial_checkpoint = lambda: (_ for _ in ()).throw(
                RuntimeError("private export detail")
            )
            orchestrator.agents = {"A": Agent()}
            raise SystemExit(23)
        """)
        env = os.environ.copy()
        env["AGENTS_DEBATE_OUTPUTS_DIR"] = str(tmp_path)
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )

        assert completed.returncode == 23, completed.stderr
        assert "private export detail" not in completed.stderr
        assert "private cleanup detail" not in completed.stderr
