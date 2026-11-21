"""H15 local Feishu webhook controls and mention routing integration."""

import json
import threading
import time

import pytest

pytest.importorskip("fastapi", reason="H15 webhook integration requires FastAPI")
from fastapi.testclient import TestClient

from agents_debate import commands
from agents_debate.agents.feishu_provider_agent import FeishuProviderAgent
from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.core.state import create_initial_state
from agents_debate.providers.base import AgentResult
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server import webhook_server


def _event(message_id, text, mentions=None):
    message = {
        "message_id": message_id,
        "message_type": "text",
        "content": json.dumps({"text": text}),
        "create_time": str(int(time.time() * 1000)),
    }
    if mentions:
        message["mentions"] = mentions
    return {
        "type": "im.message.receive_v1",
        "token": "synthetic-token",
        "event": {
            "sender": {"sender_id": {"open_id": "ou_test"}, "sender_type": "user"},
            "chat": {"chat_id": "oc_test"},
            "message": message,
        },
    }


@pytest.fixture
def feishu_client(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(webhook_server, "get_message_gateway", lambda: gateway)
    monkeypatch.setattr(commands, "get_message_gateway", lambda: gateway)
    manager = MultiFeishuBotManager(
        [
            {
                "app_id": "cli_test",
                "app_secret": "synthetic-secret",
                "verification_token": "synthetic-token",
            }
        ]
    )
    bot = manager.get_bot("bot_0")
    assert bot is not None
    sent_replies = []
    bot.send_message = lambda **kwargs: sent_replies.append(kwargs)
    app = webhook_server.create_app(
        bot_manager=manager,
        bot_name_mapping={"Bot_1": "Alice Smith", "Bot_2": "中立者"},
        strict_bot_tokens=True,
    )
    return TestClient(app), gateway, sent_replies


def test_feishu_slash_commands_pause_resume_and_stop_shared_gateway(feishu_client):
    client, gateway, replies = feishu_client

    assert client.post("/webhook/feishu/bot_0", json=_event("cmd-1", "/pause")).status_code == 200
    assert gateway.get_status()["pause_requested"] is True
    resumed = {}
    worker = threading.Thread(
        target=lambda: resumed.setdefault("stopped", gateway.wait_if_paused(poll_seconds=0.01)),
        daemon=True,
    )
    worker.start()
    time.sleep(0.05)
    assert worker.is_alive(), "pause command did not hold the debate worker"

    assert (
        client.post(
            "/webhook/feishu/bot_0", json=_event("cmd-2", "/resume continue with the concern")
        ).status_code
        == 200
    )
    worker.join(timeout=1)
    assert not worker.is_alive()
    assert resumed["stopped"] is False
    interrupt = gateway.check_and_clear_interrupt()
    assert interrupt is not None
    assert interrupt["message"] == "continue with the concern"
    assert gateway.get_status()["pause_requested"] is False

    assert client.post("/webhook/feishu/bot_0", json=_event("cmd-3", "/pause")).status_code == 200
    stopped = {}
    worker = threading.Thread(
        target=lambda: stopped.setdefault("stopped", gateway.wait_if_paused(poll_seconds=0.01)),
        daemon=True,
    )
    worker.start()
    time.sleep(0.05)
    assert worker.is_alive()
    assert client.post("/webhook/feishu/bot_0", json=_event("cmd-4", "/stop")).status_code == 200
    worker.join(timeout=1)
    assert not worker.is_alive()
    assert stopped["stopped"] is True
    assert gateway.get_status()["stop_requested"] is True
    assert len(replies) == 4


def test_feishu_webhook_bare_resume_unpauses_without_adding_message(feishu_client):
    client, gateway, _replies = feishu_client

    assert (
        client.post("/webhook/feishu/bot_0", json=_event("bare-pause", "/pause")).status_code == 200
    )
    assert (
        client.post("/webhook/feishu/bot_0", json=_event("bare-resume", "/resume")).status_code
        == 200
    )

    assert gateway.pause_event.is_set()
    assert gateway.check_interrupt() is None


def test_feishu_resume_after_stop_does_not_queue_stale_interrupt(feishu_client):
    client, gateway, replies = feishu_client

    stopped = client.post("/webhook/feishu/bot_0", json=_event("stop-first", "/stop"))
    resumed = client.post(
        "/webhook/feishu/bot_0",
        json=_event("resume-after-stop", "/resume stale follow-up"),
    )

    assert stopped.status_code == resumed.status_code == 200
    assert gateway.check_stop() is True
    assert gateway.check_interrupt() is None
    assert gateway.get_status()["pause_requested"] is False
    assert len(replies) == 2


def test_feishu_mention_routes_to_the_configured_agent(feishu_client):
    client, gateway, _replies = feishu_client
    response = client.post(
        "/webhook/feishu/bot_0",
        json=_event(
            "mention-1",
            "Please respond",
            mentions=[
                {
                    "id": "ou_mentioned",
                    "key": "@_user_1",
                    "name": " 中立者 ",
                }
            ],
        ),
    )

    assert response.status_code == 200
    assert gateway.has_pending_messages("Bot_2")
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == "Bot_2"


def test_feishu_webhook_interrupt_stops_inflight_provider(feishu_client):
    client, gateway, _replies = feishu_client
    started = threading.Event()
    stopped = threading.Event()

    class BlockingProvider:
        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            started.set()
            stopped.wait(timeout=3)
            return AgentResult(
                success=False,
                result="",
                trajectory=[],
                metadata={},
                error="synthetic provider interrupted",
            )

        def stop(self):
            stopped.set()

    agent = ProviderAgent(
        name="Bot_1",
        persona="analyst",
        stance="support",
        provider=BlockingProvider(),
    )
    agent.message_gateway = gateway
    state = create_initial_state(
        "Should a public library extend weekday hours?",
        [{"name": "Bot_1", "stance": "support", "role": "analyst"}],
        {},
    )
    errors = []

    def speak():
        try:
            agent.generate_response(state)
        except RuntimeError as exc:
            errors.append(str(exc))

    worker = threading.Thread(target=speak, daemon=True)
    worker.start()
    try:
        assert started.wait(timeout=1), "provider call did not start"
        response = client.post(
            "/webhook/feishu/bot_0", json=_event("interrupt-live-1", "Please consider cost")
        )
        assert response.status_code == 200
        assert stopped.wait(timeout=1), "Feishu interrupt did not stop the active provider"
        worker.join(timeout=1)
        assert not worker.is_alive()
        assert errors == ["speech aborted by interrupt"]
    finally:
        stopped.set()
        worker.join(timeout=1)


def test_feishu_longpoll_targeted_mention_stops_stale_speaker(monkeypatch):
    from agents_debate.agents import feishu_provider_agent
    from agents_debate.core import message_gateway as gateway_module

    gateway = MessageGateway()
    monkeypatch.setattr(gateway_module, "get_message_gateway", lambda: gateway)
    started = threading.Event()
    stopped = threading.Event()

    class BlockingProvider:
        def call_agent(self, instruction, system_prompt=None):
            started.set()
            stopped.wait(timeout=3)
            return AgentResult(
                success=False,
                result="",
                trajectory=[],
                metadata={},
                error="synthetic provider interrupted",
            )

        def stop(self):
            stopped.set()

    provider = BlockingProvider()
    monkeypatch.setattr(
        feishu_provider_agent, "create_provider", lambda *_args, **_kwargs: provider
    )
    agent = FeishuProviderAgent(
        name="Bot_3",
        feishu_provider=object(),
        chat_id="synthetic-chat",
        role="supporter",
    )
    state = create_initial_state(
        "A synthetic debate topic",
        [
            {"name": "Bot_1", "stance": "oppose"},
            {"name": "Bot_2", "stance": "neutral"},
            {"name": "Bot_3", "stance": "support"},
        ],
        {},
    )
    errors = []

    def speak():
        try:
            agent.generate_response(state)
        except RuntimeError as exc:
            errors.append(str(exc))

    worker = threading.Thread(target=speak, daemon=True)
    worker.start()
    try:
        assert started.wait(timeout=1)
        gateway.request_interrupt(
            "A user mentioned the neutral participant",
            source="at_trigger",
            target_agent="Bot_2",
        )
        assert stopped.wait(timeout=1), "targeted mention did not stop the stale provider call"
        worker.join(timeout=1)
        assert not worker.is_alive()
        assert errors == ["speech aborted by interrupt"]
        assert gateway.check_interrupt()["target_agent"] == "Bot_2"
    finally:
        stopped.set()
        worker.join(timeout=1)
