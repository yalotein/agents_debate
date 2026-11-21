"""The GUI worker runs the one run lifecycle, ``run_debate`` (RC-10, NEW-018, NEW-019).

The worker is driven with fake seats: no CLI, no Streamlit server.
"""

import importlib.util
import time
from pathlib import Path

import pytest

from agents_debate.engine import graph as orchestrator_module
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import live_gateways, reset_message_gateway
from agents_debate.engine.slots import (
    MAX_CONCURRENT_DEBATES,
    release_debate_slot,
    try_acquire_debate_slot,
)
from agents_debate.engine import DebateOrchestrator
from tests.test_memory_recall import FakeMemoryClient

CANARY = "PRIVATE_SEAT_EXCEPTION_CANARY"


@pytest.fixture(scope="module")
def gui():
    app_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
    spec = importlib.util.spec_from_file_location("agents_debate_gui_lifecycle_test", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SessionState(dict):
    __getattr__ = dict.get

    def __setattr__(self, key, value):
        self[key] = value


class Seat:
    def __init__(self, name, fail=False, seen=None):
        self.name, self.stance, self.role, self.provider = name, "neutral", "participant", None
        self.fail, self.seen = fail, seen

    def generate_response(self, state, memory_context=None):
        if self.seen is not None:
            self.seen.append(list(live_gateways()))
        if self.fail:
            raise RuntimeError(CANARY)
        return (f"{self.name} speaks", [])


def start_gui_run(gui, monkeypatch, tmp_path, seats, memory=None):
    """Set up an orchestrator as start_debate does and run the GUI worker to its end."""
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    monkeypatch.setattr(orchestrator_module, "create_memory_client", lambda _cfg: memory)
    reset_message_gateway()
    config = DebateConfig(
        topic="lifecycle topic",
        agents=[AgentConfig(name=seat.name, role="participant") for seat in seats],
        termination=TerminationConfig(max_rounds=1),
    )
    orch = DebateOrchestrator()
    orch.setup(config, prebuilt_agents={seat.name: seat for seat in seats})
    session = SessionState(gui_session_id="s-1", orchestrator=orch, max_rounds=1)
    monkeypatch.setattr(gui.st, "session_state", session)
    gui.run_debate_thread(config)
    runner = session.debate_runner
    deadline = time.monotonic() + 30
    while runner.status == "running" and time.monotonic() < deadline:
        time.sleep(0.05)
    return orch, runner


def test_failed_speech_finishes_aborted_and_archives(gui, monkeypatch, tmp_path):
    """NEW-018: the GUI used to stay "running" and write no archive."""
    _orch, runner = start_gui_run(
        gui, monkeypatch, tmp_path, [Seat("A0", fail=True), Seat("A1", fail=True)]
    )
    assert runner.status == "finished"
    assert runner.result["status"] == "aborted"
    archive = Path(runner.result["export_path"])
    assert archive.parent == tmp_path and archive.stem.endswith("_aborted")
    text = archive.read_text(encoding="utf-8")
    assert "Speech failed; see sanitized application diagnostics" in text
    assert CANARY not in text


def test_gui_debate_is_live_and_opens_memory_on_its_topic(gui, monkeypatch, tmp_path):
    """NEW-019: control routes and the CLI find a GUI debate among the live ones."""
    seen = []
    memory = FakeMemoryClient()
    started = []
    memory.start_investigation = lambda topic: started.append(topic) or "inv-1"
    orch, runner = start_gui_run(
        gui, monkeypatch, tmp_path, [Seat("A0", seen=seen), Seat("A1")], memory
    )
    assert runner.status == "finished" and runner.result["status"] == "completed"
    assert seen and all(orch.message_gateway in live for live in seen)
    assert orch.message_gateway not in live_gateways()
    assert started == ["lifecycle topic"]
    assert len(list(tmp_path.glob("*.json"))) == 1


def test_start_past_the_slot_limit_is_refused(gui, monkeypatch, tmp_path):
    held = [try_acquire_debate_slot() for _ in range(MAX_CONCURRENT_DEBATES)]
    try:
        _orch, runner = start_gui_run(gui, monkeypatch, tmp_path, [Seat("A0"), Seat("A1")])
    finally:
        for acquired in held:
            if acquired:
                release_debate_slot()
    assert runner.status == "error"
    assert "At most" in runner.error
    assert list(tmp_path.glob("*.json")) == []


def test_stop_that_unwinds_with_an_exception_is_a_stop(monkeypatch, tmp_path):
    """The stop button kills the CLI; a graph that then raises is stopped, not failed."""
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    reset_message_gateway()
    config = DebateConfig(
        topic="stop race",
        agents=[AgentConfig(name=n, role="participant") for n in ("A0", "A1")],
        termination=TerminationConfig(max_rounds=1),
    )
    orch = DebateOrchestrator()
    orch.setup(config, prebuilt_agents={n: Seat(n) for n in ("A0", "A1")})

    def killed(*_args, **_kwargs):
        orch.message_gateway.request_stop()
        raise RuntimeError(CANARY)

    monkeypatch.setattr(orch.graph, "invoke", killed)
    result = orch.run_debate(output_dir=str(tmp_path))
    assert result["status"] == "stopped" and result["success"] is False
    assert CANARY not in result["error"]


def test_a_refused_start_opens_no_memory_investigation_and_closes_the_client(
    gui, monkeypatch, tmp_path
):
    """F6: a third GUI user past the slot cap leaked an investigation and an engine."""
    memory = FakeMemoryClient()
    started, closed = [], []
    memory.start_investigation = lambda topic: started.append(topic) or "inv-1"
    memory.close = lambda: closed.append(True)
    held = [try_acquire_debate_slot() for _ in range(MAX_CONCURRENT_DEBATES)]
    try:
        _orch, runner = start_gui_run(gui, monkeypatch, tmp_path, [Seat("A0")], memory)
    finally:
        for acquired in held:
            if acquired:
                release_debate_slot()
    assert runner.result["status"] == "refused"
    assert started == [] and closed == [True]


def test_a_stop_before_the_first_speech_is_no_archive_save_failure(gui):
    """F7: no speech means no archive, not a disk or permission problem."""
    for result in (
        {"success": False, "status": "stopped", "error": "Stop requested via message gateway"},
        {"success": False, "status": "stopped", "state": {}, "export_path": None},
    ):
        session = SessionState(archive_save_error=True)
        gui.apply_archive_outcome(session, result)
        assert session.archive_save_error is False


def test_the_shutdown_reaper_writes_into_the_runs_own_folder(monkeypatch, tmp_path):
    """F5: a SIGTERM partial export of a GUI debate stays in the user's folder."""
    shared, own = tmp_path / "shared", tmp_path / "users" / "alice"
    own.mkdir(parents=True)
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(shared))
    reset_message_gateway()
    reaped = []

    class Reaped(Seat):
        def generate_response(self, state, memory_context=None):
            if self.name == "A1":
                reaped.append(orch.export_partial_checkpoint())
            return super().generate_response(state, memory_context)

    config = DebateConfig(
        topic="reaper folder",
        agents=[AgentConfig(name=n, role="participant") for n in ("A0", "A1")],
        termination=TerminationConfig(max_rounds=1),
    )
    orch = DebateOrchestrator()
    orch.setup(config, prebuilt_agents={n: Reaped(n) for n in ("A0", "A1")})
    orch.run_debate(output_dir=str(own))
    assert reaped and reaped[0] and Path(reaped[0]).parent == own
    assert not shared.exists() or list(shared.glob("*.json")) == []
