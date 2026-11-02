"""H03 pause/resume message delivery into the next real graph context."""

import contextlib
import io
import threading

import pytest

pytest.importorskip("fastapi", reason="H03 resume-context integration requires FastAPI")
from fastapi.testclient import TestClient

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server import webhook_server


def test_http_resume_message_race_does_not_let_next_agent_pass_without_context(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(webhook_server, "get_message_gateway", lambda: gateway)
    manager = MultiFeishuBotManager([{"app_id": "h03-test", "app_secret": "secret"}])
    client = TestClient(
        webhook_server.create_app(
            bot_manager=manager,
            control_token="h03-control-token",
            strict_bot_tokens=False,
        )
    )
    headers = {"X-Debate-Token": "h03-control-token"}

    first_entered = threading.Event()
    release_first = threading.Event()
    second_checkpoint = threading.Event()
    second_entered = threading.Event()
    atomic_resume_started = threading.Event()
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
    original_resume_with_message = gateway.resume_with_message

    def observe_atomic_resume(message="", source="unknown"):
        atomic_resume_started.set()
        return original_resume_with_message(message, source=source)

    monkeypatch.setattr(gateway, "resume_with_message", observe_atomic_resume)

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
        topic="H03 resume context fixture",
        agents=[AgentConfig(name=name, role="participant") for name in ("A", "B")],
        termination=TerminationConfig(max_rounds=1, enable_early_termination=False),
    )
    orchestrator = DebateOrchestrator(use_provider_agent=True, message_gateway=gateway)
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

        response = {}

        def resume_with_message():
            response["http"] = client.post(
                "/api/control/resume",
                headers=headers,
                json={"message": "Consider the budget constraint before concluding."},
            )

        control = threading.Thread(target=resume_with_message, daemon=True)
        control.start()
        assert atomic_resume_started.wait(timeout=3)
        control.join(timeout=3)
        assert not control.is_alive(), "resume request did not finish"
        assert response["http"].status_code == 200

        assert second_entered.wait(timeout=3), "next agent did not continue after resume"
        worker.join(timeout=5)
        assert not worker.is_alive(), "debate did not finish"
        assert result["value"]["success"] is True
        assert any(
            "Consider the budget constraint before concluding." in item
            for context in second_contexts
            for item in context
        ), "resumed human argument was missing from subsequent agent context"
    finally:
        release_first.set()
        gateway.resume()
        worker.join(timeout=1)
        if worker.is_alive():
            gateway.request_stop()
            worker.join(timeout=2)


def test_http_resume_without_message_preserves_real_graph_state(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(webhook_server, "get_message_gateway", lambda: gateway)
    manager = MultiFeishuBotManager([{"app_id": "h02-test", "app_secret": "secret"}])
    client = TestClient(
        webhook_server.create_app(
            bot_manager=manager,
            control_token="h02-control-token",
            strict_bot_tokens=False,
        )
    )
    headers = {"X-Debate-Token": "h02-control-token"}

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
        termination=TerminationConfig(max_rounds=1, enable_early_termination=False),
    )
    orchestrator = DebateOrchestrator(use_provider_agent=True, message_gateway=gateway)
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

        response = client.post("/api/control/resume", headers=headers)
        assert response.status_code == 200
        assert response.json()["message"] == ""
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
