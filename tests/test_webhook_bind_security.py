from __future__ import annotations

import pytest

pytest.importorskip("fastapi", reason="webhook server needs fastapi")
from fastapi.testclient import TestClient

from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server import webhook_server


def test_create_app_fails_closed_by_default_for_tokenless_bots():
    manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])
    client = TestClient(webhook_server.create_app(bot_manager=manager))

    response = client.post(
        "/webhook/feishu/bot_0", json={"type": "im.message.receive_v1", "event": {}}
    )

    assert response.status_code == 503


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("127.0.0.1", True),
        ("127.0.0.2", True),
        ("localhost", True),
        ("LOCALHOST.", True),
        ("::1", True),
        ("0:0:0:0:0:0:0:1", True),
        ("0.0.0.0", False),
        ("::", False),
        ("192.0.2.1", False),
        ("external.example", False),
    ],
)
def test_loopback_classification_uses_address_semantics(host: str, expected: bool):
    assert webhook_server._is_loopback_host(host) is expected


@pytest.mark.parametrize("host", ["0.0.0.0", "::"])
def test_run_server_warns_for_ipv4_and_ipv6_wildcard_bind(monkeypatch, capsys, host):
    captured = {}

    def fake_run(app, *, host, port):
        captured.update(app=app, host=host, port=port)

    monkeypatch.delenv("WEBHOOK_HOST", raising=False)
    monkeypatch.setattr(webhook_server.uvicorn, "run", fake_run)
    manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])

    webhook_server.run_server(host=host, bot_manager=manager)

    assert captured["host"] == host
    assert captured["app"].state.strict_bot_tokens is True
    assert "WARNING: bound to all interfaces" in capsys.readouterr().out


@pytest.mark.parametrize("host", ["0.0.0.0", "::"])
def test_wildcard_bind_does_not_fall_back_to_tokenless_webhook(monkeypatch, host):
    captured = {}

    def fake_run(app, *, host, port):
        captured.update(app=app, host=host, port=port)

    monkeypatch.setattr(webhook_server.uvicorn, "run", fake_run)
    manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])
    webhook_server.run_server(host=host, bot_manager=manager)

    response = TestClient(captured["app"]).post(
        "/webhook/feishu/bot_0",
        json={"type": "im.message.receive_v1", "event": {}},
    )

    assert captured["host"] == host
    assert captured["app"].state.strict_bot_tokens is True
    assert response.status_code == 503


def test_run_server_keeps_loopback_permissive_and_defaults_to_ipv4_loopback(monkeypatch):
    captured = {}

    def fake_run(app, *, host, port):
        captured.update(app=app, host=host, port=port)

    monkeypatch.delenv("WEBHOOK_HOST", raising=False)
    monkeypatch.setattr(webhook_server.uvicorn, "run", fake_run)
    manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])

    webhook_server.run_server(bot_manager=manager)

    assert captured["host"] == "127.0.0.1"
    assert captured["app"].state.strict_bot_tokens is False


@pytest.mark.parametrize(
    ("configured_host", "expected_host", "strict"),
    [
        (None, "127.0.0.1", False),
        ("", "127.0.0.1", False),
        ("127.0.0.2", "127.0.0.2", False),
        ("::1", "::1", False),
        ("0.0.0.0", "0.0.0.0", True),
        ("::", "::", True),
        ("192.0.2.10", "192.0.2.10", True),
        ("webhook.example.test", "webhook.example.test", True),
    ],
)
def test_environment_bind_failures_never_enable_tokenless_off_loopback_webhooks(
    monkeypatch, configured_host, expected_host, strict
):
    captured = {}

    def fake_run(app, *, host, port):
        captured.update(app=app, host=host, port=port)

    if configured_host is None:
        monkeypatch.delenv("WEBHOOK_HOST", raising=False)
    else:
        monkeypatch.setenv("WEBHOOK_HOST", configured_host)
    monkeypatch.setattr(webhook_server.uvicorn, "run", fake_run)
    manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])

    webhook_server.run_server(bot_manager=manager)

    assert captured["host"] == expected_host
    assert captured["app"].state.strict_bot_tokens is strict
    response = TestClient(captured["app"]).post(
        "/webhook/feishu/bot_0", json={"type": "im.message.receive_v1", "event": {}}
    )
    assert response.status_code == (503 if strict else 200)


def test_off_loopback_server_rejects_tokenless_event_end_to_end(monkeypatch):
    captured = {}

    def fake_run(app, *, host, port):
        captured.update(app=app, host=host, port=port)

    monkeypatch.setattr(webhook_server.uvicorn, "run", fake_run)
    manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])
    webhook_server.run_server(host="debate.example", bot_manager=manager)

    response = TestClient(captured["app"]).post(
        "/webhook/feishu/bot_0",
        json={"type": "im.message.receive_v1", "event": {}},
    )

    assert captured["host"] == "debate.example"
    assert captured["app"].state.strict_bot_tokens is True
    assert response.status_code == 503


def test_server_startup_aborts_if_security_app_initialization_fails(monkeypatch):
    run_called = False

    def fail_create_app(*args, **kwargs):
        raise RuntimeError("security configuration unavailable")

    def fake_run(*args, **kwargs):
        nonlocal run_called
        run_called = True

    monkeypatch.setattr(webhook_server, "create_app", fail_create_app)
    monkeypatch.setattr(webhook_server.uvicorn, "run", fake_run)

    with pytest.raises(RuntimeError, match="security configuration unavailable"):
        webhook_server.run_server(host="0.0.0.0")

    assert run_called is False
