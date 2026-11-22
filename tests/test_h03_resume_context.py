"""H03 pause and a message-free resume keep the real graph state (the GUI's resume button).

The HTTP resume route with a message went with the webhook server (row 5.6).
"""

import contextlib
import io
import threading

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.engine import DebateOrchestrator


def test_resume_without_message_preserves_real_graph_state(monkeypatch):
    gateway = MessageGateway()

    first_entered = threading.Event()
    release_first = threading.Event()
    second_checkpoint = threading.Event()
    second_entered = threading.Event()
    result: dict = {}
    second_contexts: list[list[str]] = []
    original_wait = gateway.wait_if_paused
    wait_count = 0
    wait_lock = threading.Lock()

    def observe_checkpoint(poll_seconds=0.5):
        nonlocal wait_count
        with wait_lock:
            wait_count += 1
            if wait_count == 2:
                second_checkpoint.set()
        return original_wait(poll_seconds=poll_seconds)

    monkeypatch.setattr(gateway, "wait_if_paused", observe_checkpoint)

    class ControlledAgent:
        def __init__(self, name):
            self.name = name
            self.stance = "neutral"
            self.role = "participant"
            self.provider = None

        def generate_response(self, state, memory_context=None):
            if self.name == "A":
                first_entered.set()
                assert release_first.wait(timeout=3), "test did not release first speech"
            else:
                second_entered.set()
                second_contexts.append(
                    [str(message.get("content", "")) for message in state["messages"]]
                )
            return (f"{self.name} deterministic speech", [])

    config = DebateConfig(
        topic="H02 message-free resume fixture",
        agents=[AgentConfig(name=name, role="participant") for name in ("A", "B")],
        termination=TerminationConfig(max_rounds=1),
    )
    orchestrator = DebateOrchestrator(message_gateway=gateway)
    with contextlib.redirect_stdout(io.StringIO()):
        orchestrator.setup(
            config,
            prebuilt_agents={name: ControlledAgent(name) for name in ("A", "B")},
        )

    def run_debate():
        with contextlib.redirect_stdout(io.StringIO()):
            result["value"] = orchestrator.run_debate()

    worker = threading.Thread(target=run_debate, daemon=True)
    worker.start()
    try:
        assert first_entered.wait(timeout=3), "first agent did not begin its speech"
        assert gateway.request_pause() is True
        release_first.set()
        assert second_checkpoint.wait(timeout=3), "graph did not reach the next speech boundary"

        assert gateway.resume() is True
        assert second_entered.wait(timeout=3), "next agent did not continue after resume"
        worker.join(timeout=5)

        assert not worker.is_alive(), "debate did not finish after message-free resume"
        assert result["value"]["success"] is True
        assert any("A deterministic speech" in item for item in second_contexts[0])
        assert not any("[Interrupt]" in item for item in second_contexts[0])
        assert gateway.check_interrupt() is None
    finally:
        release_first.set()
        gateway.resume()
        worker.join(timeout=1)
        if worker.is_alive():
            gateway.request_stop()
            worker.join(timeout=2)
