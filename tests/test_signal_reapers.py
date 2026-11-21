"""Signal reapers: SIGINT/SIGTERM and interpreter exit stop debater CLIs and save the transcript.

Review 2026-10-04 H-31/M-05: nothing killed debater CLI subprocesses when the
host process got SIGTERM (Ctrl-C, docker stop).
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

from agents_debate.engine import DebateOrchestrator


from tests.test_stop_and_abort import FakeAgent, FakeProvider


class TestSignalReapers:
    def test_orchestrators_register_themselves(self):
        orchestrator = DebateOrchestrator()
        from agents_debate.engine import shutdown as orch_module

        assert orchestrator in orch_module._LIVE_ORCHESTRATORS

    def test_reaper_cleans_all_live_providers(self):
        from agents_debate.engine import shutdown as orch_module

        provider = FakeProvider()
        orchestrator = DebateOrchestrator()
        orchestrator.agents = {"A": FakeAgent(provider)}
        # _cleanup_all_providers is what handlers call; _reap_providers
        # itself re-raises the signal, which would kill this test process.
        orch_module._cleanup_all_providers()
        assert provider.cleaned == 1

    def test_install_reapers_registers_handlers(self, monkeypatch):
        import signal as signal_module

        from agents_debate.engine import shutdown as orch_module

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
            from agents_debate.engine import DebateOrchestrator, install_signal_reapers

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
            orchestrator = DebateOrchestrator()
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
            from agents_debate.engine import DebateOrchestrator, install_signal_reapers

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
            orchestrator = DebateOrchestrator()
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
            from agents_debate.engine import DebateOrchestrator, install_signal_reapers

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
            from agents_debate.engine import DebateOrchestrator, install_signal_reapers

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
            from agents_debate.engine import DebateOrchestrator, install_signal_reapers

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
