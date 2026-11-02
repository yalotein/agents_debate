"""H01 pause integration at the real LangGraph speech boundary.

This is deterministic local orchestration evidence, not real-provider or
frozen-candidate acceptance.
"""

import contextlib
import io
import threading

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import get_message_gateway, reset_message_gateway
from agents_debate.orchestrator import DebateOrchestrator


def test_pause_during_speech_holds_next_agent_until_resume(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    reset_message_gateway()
    gateway = get_message_gateway()
    first_entered = threading.Event()
    release_first = threading.Event()
    second_checkpoint = threading.Event()
    second_entered = threading.Event()
    calls: list[str] = []
    result: dict = {}

    original_wait_if_paused = gateway.wait_if_paused
    wait_lock = threading.Lock()
    wait_count = 0

    def observe_checkpoint(poll_seconds=0.5):
        nonlocal wait_count
        with wait_lock:
            wait_count += 1
            if wait_count == 2:
                second_checkpoint.set()
        return original_wait_if_paused(poll_seconds=poll_seconds)

    monkeypatch.setattr(gateway, "wait_if_paused", observe_checkpoint)

    class ControlledAgent:
        def __init__(self, name):
            self.name = name
            self.stance = "neutral"
            self.role = "participant"
            self.provider = None

        def generate_response(self, _state, memory_context=None):
            calls.append(self.name)
            if self.name == "A":
                first_entered.set()
                assert release_first.wait(timeout=3), "test did not release first speech"
            else:
                second_entered.set()
            return (f"{self.name} deterministic speech", [])

    config = DebateConfig(
        topic="H01 pause boundary fixture",
        agents=[AgentConfig(name=name, role="participant") for name in ("A", "B")],
        termination=TerminationConfig(max_rounds=1, enable_early_termination=False),
    )
    orchestrator = DebateOrchestrator(use_provider_agent=True)
    with contextlib.redirect_stdout(io.StringIO()):
        orchestrator.setup(
            config,
            prebuilt_agents={name: ControlledAgent(name) for name in ("A", "B")},
        )

        def run():
            with contextlib.redirect_stdout(io.StringIO()):
                result["value"] = orchestrator.run_debate()

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        try:
            assert first_entered.wait(timeout=3), "first agent did not begin its speech"
            assert gateway.request_pause() is True
            release_first.set()

            assert second_checkpoint.wait(timeout=3), "graph did not reach the next speech boundary"
            assert calls == ["A"]
            assert not second_entered.is_set(), "next agent spoke while debate was paused"

            assert gateway.resume() is True
            worker.join(timeout=5)
            assert not worker.is_alive(), "debate did not finish after resume"
            assert second_entered.is_set()
            assert calls == ["A", "B"]
            assert result["value"]["success"] is True
            speeches = [
                message["agent_name"]
                for message in result["value"]["state"]["messages"]
                if message["agent_name"] in {"A", "B"}
            ]
            assert speeches == ["A", "B"]
        finally:
            release_first.set()
            gateway.resume()
            worker.join(timeout=1)
            if worker.is_alive():
                gateway.request_stop()
                worker.join(timeout=2)
            reset_message_gateway()
