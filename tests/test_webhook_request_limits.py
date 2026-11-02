from __future__ import annotations

import json

import pytest

pytest.importorskip("fastapi", reason="webhook server needs fastapi")
from fastapi.testclient import TestClient

from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server.webhook_server import create_app


def make_client(limit: int = 128) -> TestClient:
    manager = MultiFeishuBotManager(
        [
            {
                "app_id": "cli_test",
                "app_secret": "secret",
                "verification_token": "test-token",
            }
        ]
    )
    app = create_app(
        bot_manager=manager,
        control_token="control-test-token",
        strict_bot_tokens=False,
        max_request_body_bytes=limit,
    )
    return TestClient(app)


def test_oversized_webhook_challenge_is_413():
    client = make_client()
    response = client.post(
        "/webhook/feishu/bot_0",
        json={
            "type": "url_verification",
            "token": "test-token",
            "challenge": "x" * 200,
        },
    )

    assert response.status_code == 413
    assert len(response.content) < 100


def test_chunked_body_is_counted_without_content_length():
    client = make_client()
    chunks = iter(
        [
            b'{"type":"url_verification","token":"test-token","challenge":"',
            b"x" * 100,
            b'"}',
        ]
    )

    response = client.post(
        "/webhook/feishu/bot_0",
        content=chunks,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413


@pytest.mark.parametrize("content_type", ["text/plain", "application/xml", None])
def test_non_json_content_types_are_415(content_type: str | None):
    headers = {"Content-Type": content_type} if content_type else {}
    response = make_client().post(
        "/webhook/feishu/bot_0",
        content=b'{"type":"url_verification","token":"test-token"}',
        headers=headers,
    )

    assert response.status_code == 415


def test_malformed_json_is_rejected_without_server_error():
    response = make_client().post(
        "/webhook/feishu/bot_0",
        content=b"{",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 400


def test_json_suffix_media_type_is_accepted():
    payload = {
        "type": "url_verification",
        "token": "test-token",
        "challenge": "small",
    }
    response = make_client().post(
        "/webhook/feishu/bot_0",
        content=json.dumps(payload),
        headers={"Content-Type": "application/vnd.feishu+json; charset=utf-8"},
    )

    assert response.status_code == 200
    assert response.json() == {"challenge": "small"}


def test_size_guard_does_not_restrict_health_route():
    response = make_client(limit=8).get("/health")

    assert response.status_code == 200


def test_oversized_resume_control_body_is_limited_after_auth():
    response = make_client().post(
        "/api/control/resume",
        content=b"x" * 200,
        headers={"X-Debate-Token": "control-test-token"},
    )

    assert response.status_code == 413


def test_default_request_body_limit_is_one_mib():
    manager = MultiFeishuBotManager(
        [
            {
                "app_id": "cli_test",
                "app_secret": "secret",
                "verification_token": "test-token",
            }
        ]
    )
    client = TestClient(create_app(bot_manager=manager, strict_bot_tokens=False))
    response = client.post(
        "/webhook/feishu/bot_0",
        json={
            "type": "url_verification",
            "token": "test-token",
            "challenge": "x" * 1_048_576,
        },
    )

    assert response.status_code == 413


def test_non_positive_request_body_limit_fails_during_app_creation():
    manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])

    with pytest.raises(ValueError, match="max_request_body_bytes must be greater than zero"):
        create_app(bot_manager=manager, max_request_body_bytes=0)
