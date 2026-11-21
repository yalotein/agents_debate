"""H10 ordered/replayed authenticated HTTP control commands."""

import pytest

pytest.importorskip("fastapi", reason="H10 HTTP control ordering requires FastAPI")
from fastapi.testclient import TestClient

from agents_debate.core.message_gateway import MessageGateway, begin_debate
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server import webhook_server


def test_ordered_duplicate_controls_are_state_idempotent_and_stop_is_terminal(monkeypatch):
    gateway = MessageGateway()
    begin_debate(gateway)  # control routes act only on a live debate
    manager = MultiFeishuBotManager([{"app_id": "h10-test", "app_secret": "secret"}])
    app = webhook_server.create_app(
        bot_manager=manager,
        control_token="h10-control-token",
        strict_bot_tokens=False,
    )
    client = TestClient(app)
    headers = {"X-Debate-Token": "h10-control-token"}

    # Duplicate pause is accepted but leaves the gateway paused.
    assert client.post("/api/control/pause", headers=headers).status_code == 200
    assert gateway.get_status()["pause_requested"] is True
    assert client.post("/api/control/pause", headers=headers).status_code == 200
    assert gateway.get_status()["pause_requested"] is True

    # Duplicate message-free resume leaves it running and adds no interrupt.
    assert client.post("/api/control/resume", headers=headers, json={}).status_code == 200
    assert gateway.get_status()["pause_requested"] is False
    assert client.post("/api/control/resume", headers=headers, json={}).status_code == 200
    assert gateway.get_status()["pause_requested"] is False
    assert gateway.check_interrupt() is None

    # Pause again, then stop twice. The terminal state cannot be revived.
    assert client.post("/api/control/pause", headers=headers).status_code == 200
    assert client.post("/api/control/stop", headers=headers).status_code == 200
    assert client.post("/api/control/stop", headers=headers).status_code == 200
    assert client.post("/api/control/pause", headers=headers).status_code == 409
    assert client.post("/api/control/resume", headers=headers, json={}).status_code == 409
    assert gateway.check_stop() is True
    assert gateway.get_status()["pause_requested"] is False
    assert gateway.check_interrupt() is None
