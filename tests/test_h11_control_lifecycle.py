"""H11 HTTP control ordering after a terminal stop request."""

import pytest

pytest.importorskip("fastapi", reason="H11 control lifecycle requires FastAPI")
from fastapi.testclient import TestClient

from agents_debate.core.message_gateway import MessageGateway, begin_debate
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server import webhook_server


@pytest.fixture
def stopped_control_client(monkeypatch):
    gateway = MessageGateway()
    begin_debate(gateway)  # control routes act only on a live debate
    manager = MultiFeishuBotManager([{"app_id": "test", "app_secret": "secret"}])
    app = webhook_server.create_app(
        bot_manager=manager,
        control_token="h11-control-token",
        strict_bot_tokens=False,
    )
    client = TestClient(app)
    headers = {"X-Debate-Token": "h11-control-token"}
    assert client.post("/api/control/stop", headers=headers).status_code == 200
    return client, gateway, headers


def test_http_resume_after_stop_is_rejected_without_queuing_interrupt(stopped_control_client):
    client, gateway, headers = stopped_control_client

    response = client.post(
        "/api/control/resume",
        json={"message": "must not enter a stopped debate"},
        headers=headers,
    )

    assert response.status_code == 409
    assert gateway.check_stop() is True
    assert gateway.check_interrupt() is None
    assert gateway.get_status()["pause_requested"] is False


def test_http_pause_after_stop_is_rejected(stopped_control_client):
    client, gateway, headers = stopped_control_client

    response = client.post("/api/control/pause", headers=headers)

    assert response.status_code == 409
    assert gateway.check_stop() is True
    assert gateway.get_status()["pause_requested"] is False


def test_repeated_http_stop_remains_idempotently_accepted(stopped_control_client):
    client, gateway, headers = stopped_control_client

    response = client.post("/api/control/stop", headers=headers)

    assert response.status_code == 200
    assert gateway.check_stop() is True
