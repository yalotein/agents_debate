from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("fastapi", reason="webhook server needs fastapi")
from fastapi.testclient import TestClient

from agents_debate.core.message_gateway import MessageGateway, begin_debate
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server import webhook_server

TOKEN = "webhook-replay-test-token"


def make_event(
    *,
    event_id: str | None = None,
    message_id: str | None = "msg-1",
    text: str = "please address the replay question",
    sender_type: str = "user",
) -> dict:
    header = {"event_id": event_id} if event_id else None
    message = {
        "message_type": "text",
        "content": json.dumps({"text": text}),
        "create_time": str(int(time.time() * 1000)),
    }
    if message_id:
        message["message_id"] = message_id
    event = {
        "sender": {"sender_id": {"open_id": "ou_user"}, "sender_type": sender_type},
        "chat": {"chat_id": "oc_test"},
        "message": message,
    }
    payload = {"type": "im.message.receive_v1", "token": TOKEN, "event": event}
    if header:
        payload["header"] = header
    return payload


def make_client(monkeypatch, *, control_token: str | None = None):
    manager = MultiFeishuBotManager(
        [
            {
                "app_id": "cli_test",
                "app_secret": "secret",
                "verification_token": TOKEN,
            }
        ]
    )
    gateway = MessageGateway()
    delivered = []
    delivered_lock = threading.Lock()

    def request_interrupt(message, *args, **kwargs):
        with delivered_lock:
            delivered.append(message)

    monkeypatch.setattr(gateway, "request_interrupt", request_interrupt)
    monkeypatch.setattr(webhook_server, "get_message_gateway", lambda: gateway)
    app = webhook_server.create_app(
        bot_manager=manager,
        strict_bot_tokens=False,
        control_token=control_token,
    )
    return TestClient(app), delivered


def test_duplicate_webhook_message_id_is_delivered_only_once(monkeypatch):
    client, delivered = make_client(monkeypatch)
    event = make_event(message_id="same-message")

    first = client.post("/webhook/feishu/bot_0", json=event)
    replay = client.post("/webhook/feishu/bot_0", json=event)

    assert first.status_code == replay.status_code == 200
    assert len(delivered) == 1


def test_webhook_dedup_keeps_distinct_messages_in_arrival_order(monkeypatch):
    client, delivered = make_client(monkeypatch)
    first = make_event(message_id="message-1", text="first")
    second = make_event(message_id="message-2", text="second")

    responses = [
        client.post("/webhook/feishu/bot_0", json=first),
        client.post("/webhook/feishu/bot_0", json=second),
        client.post("/webhook/feishu/bot_0", json=first),
    ]

    assert [response.status_code for response in responses] == [200, 200, 200]
    assert len(delivered) == 2
    assert "first" in delivered[0]
    assert "second" in delivered[1]


def test_webhook_ignores_bot_messages_to_prevent_feedback_loop(monkeypatch):
    client, delivered = make_client(monkeypatch)

    response = client.post(
        "/webhook/feishu/bot_0",
        json=make_event(message_id="bot-message", sender_type="app"),
    )

    assert response.status_code == 200
    assert delivered == []


def test_concurrent_duplicate_webhook_event_id_is_delivered_once(monkeypatch):
    client, delivered = make_client(monkeypatch)
    event = make_event(event_id="same-event", message_id=None)

    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(
            pool.map(lambda _: client.post("/webhook/feishu/bot_0", json=event), range(16))
        )

    assert all(response.status_code == 200 for response in responses)
    assert len(delivered) == 1


def test_messages_without_an_id_are_not_deduplicated(monkeypatch):
    client, delivered = make_client(monkeypatch)
    event = make_event(event_id=None, message_id=None)

    client.post("/webhook/feishu/bot_0", json=event)
    client.post("/webhook/feishu/bot_0", json=event)

    assert len(delivered) == 2


def test_only_the_configured_group_reaches_the_debate(monkeypatch):
    # v2 events carry chat_id on the message; the legacy "chat" field is absent.
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_debate")
    client, delivered = make_client(monkeypatch)

    for message_id, chat_id in (("m-other", "oc_other"), ("m-own", "oc_debate")):
        event = make_event(message_id=message_id, text=f"from {chat_id}")
        del event["event"]["chat"]
        event["event"]["message"]["chat_id"] = chat_id
        assert client.post("/webhook/feishu/bot_0", json=event).status_code == 200

    assert delivered == ["from oc_debate"]


def test_message_older_than_300_seconds_is_dropped(monkeypatch):
    client, delivered = make_client(monkeypatch)
    now_ms = int(time.time() * 1000)

    for message_id, created in (("m-old", now_ms - 301_000), ("m-new", now_ms)):
        event = make_event(message_id=message_id, text=message_id)
        event["event"]["message"]["create_time"] = str(created)
        client.post("/webhook/feishu/bot_0", json=event)

    assert delivered == ["m-new"]


def test_concurrent_control_requests_finish_and_stop_remains_effective(monkeypatch):
    token = "control-replay-test-token"
    client, _ = make_client(monkeypatch, control_token=token)
    gateway = webhook_server.get_message_gateway()
    begin_debate(gateway)  # control routes act only on a live debate
    paths = ["/api/control/pause", "/api/control/resume", "/api/control/stop"] * 8

    def post(path):
        response = client.post(path, headers={"X-Debate-Token": token}, json={})
        return response.status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(post, paths))

    # Pause/resume requests that race after the first stop are rejected as
    # terminal conflicts; every explicit stop remains idempotently accepted.
    assert all(status in {200, 409} for status in statuses)
    assert all(statuses[index] == 200 for index in range(2, len(paths), 3))
    assert gateway.wait_if_paused(poll_seconds=0.01) is True


def test_no_configured_group_refuses_every_chat(monkeypatch):
    """Review F4: the group check failed open when FEISHU_GROUP_CHAT_ID was unset."""
    monkeypatch.delenv("FEISHU_GROUP_CHAT_ID", raising=False)
    client, delivered = make_client(monkeypatch)

    assert client.post("/webhook/feishu/bot_0", json=make_event(text="inject")).status_code == 200

    assert delivered == []


def test_message_without_create_time_is_dropped(monkeypatch):
    client, delivered = make_client(monkeypatch)
    event = make_event(message_id="m-undated", text="undated")
    del event["event"]["message"]["create_time"]

    client.post("/webhook/feishu/bot_0", json=event)

    assert delivered == []


def test_run_server_refuses_to_start_without_a_group(monkeypatch, capsys):
    monkeypatch.delenv("FEISHU_GROUP_CHAT_ID", raising=False)
    monkeypatch.setattr(webhook_server.uvicorn, "run", lambda *a, **k: pytest.fail("started"))

    webhook_server.run_server(bot_manager=MultiFeishuBotManager([]))

    assert "FEISHU_GROUP_CHAT_ID" in capsys.readouterr().out
