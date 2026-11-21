"""Webhook and control-plane authentication.

Before these tests: the Feishu webhook verified its token only when the
caller chose to send one, and /api/control/* had no authentication at all
while the server bound 0.0.0.0. Both let a stranger stop a debate and inject
text that the next tool-enabled agent reads.
"""

import base64
import hashlib
import json
import time

import pytest

fastapi = pytest.importorskip("fastapi", reason="webhook server needs fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from agents_debate.core.config import MAX_INTERRUPT_CHARS  # noqa: E402
from agents_debate.core.message_gateway import (  # noqa: E402
    MessageGateway,
    begin_debate,
    end_debate,
    get_message_gateway,
)
from agents_debate.providers.feishu_provider import MultiFeishuBotManager  # noqa: E402
from agents_debate.server.webhook_server import create_app  # noqa: E402

BOT_TOKEN = "verification-token"
CONTROL_TOKEN = "control-token"
MESSAGE_EVENT = {"type": "im.message.receive_v1", "event": {}}
CONTROL_ROUTES = ["/api/control/pause", "/api/control/resume", "/api/control/stop"]


@pytest.fixture(autouse=True)
def _no_ambient_control_token(monkeypatch):
    monkeypatch.delenv("DEBATE_CONTROL_TOKEN", raising=False)


@pytest.fixture
def live_debate():
    """Control routes act only on a running debate; register one (conftest resets it)."""
    gateway = MessageGateway()
    begin_debate(gateway)
    return gateway


def make_client(*, bot_token=BOT_TOKEN, control_token=CONTROL_TOKEN):
    config = {"app_id": "cli_test", "app_secret": "secret"}
    if bot_token:
        config["verification_token"] = bot_token
    manager = MultiFeishuBotManager([config])
    # Token-less bots are tested here; run_server itself is always strict.
    return TestClient(
        create_app(
            bot_manager=manager,
            control_token=control_token,
            strict_bot_tokens=False,
        )
    )


def encrypted_request(payload, *, key="encrypt-key", iv=b"0123456789abcdef", timestamp=None):
    timestamp = timestamp or str(int(time.time()))
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    plaintext = json.dumps(payload, separators=(",", ":")).encode()
    padder = padding.PKCS7(algorithms.AES.block_size).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(
        algorithms.AES(hashlib.sha256(key.encode()).digest()), modes.CBC(iv)
    ).encryptor()
    ciphertext = base64.b64encode(iv + cipher.update(padded) + cipher.finalize()).decode()
    raw_body = json.dumps({"encrypt": ciphertext}, separators=(",", ":")).encode()
    nonce = "nonce-test"
    signature = hashlib.sha256((timestamp + nonce + key).encode() + raw_body).hexdigest()
    headers = {
        "content-type": "application/json",
        "X-Lark-Request-Timestamp": timestamp,
        "X-Lark-Request-Nonce": nonce,
        "X-Lark-Signature": signature,
    }
    return raw_body, headers


def make_encrypted_client():
    manager = MultiFeishuBotManager(
        [
            {
                "app_id": "cli_test",
                "app_secret": "secret",
                "encrypt_key": "encrypt-key",
                "verification_token": BOT_TOKEN,
            }
        ]
    )
    return TestClient(
        create_app(bot_manager=manager, control_token=CONTROL_TOKEN, strict_bot_tokens=True)
    )


def test_every_registered_api_route_uses_the_control_auth_guard():
    config = {"app_id": "cli_test", "app_secret": "secret"}
    manager = MultiFeishuBotManager([config])
    app = create_app(bot_manager=manager, control_token=CONTROL_TOKEN)
    api_routes = [route for route in app.routes if getattr(route, "path", "").startswith("/api/")]

    assert {route.path for route in api_routes} == {
        "/api/control/pause",
        "/api/control/resume",
        "/api/control/stop",
        "/api/status",
    }
    assert api_routes
    assert all(
        any(
            dependency.call.__name__ == "require_control_token"
            for dependency in route.dependant.dependencies
        )
        for route in api_routes
    )


class TestWebhookToken:
    def test_missing_token_is_rejected(self):
        """The old guard was `if event.token:`, so omitting it skipped auth."""
        assert make_client().post("/webhook/feishu/bot_0", json=MESSAGE_EVENT).status_code == 401

    def test_wrong_token_is_rejected(self):
        response = make_client().post(
            "/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": "wrong"}
        )
        assert response.status_code == 401

    def test_non_ascii_token_is_rejected_without_server_error(self):
        response = make_client().post(
            "/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": "无效"}
        )

        assert response.status_code == 401

    def test_correct_token_is_accepted(self):
        response = make_client().post(
            "/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": BOT_TOKEN}
        )
        assert response.status_code == 200


class TestEncryptedFeishuWebhook:
    def test_valid_signature_decrypts_v2_event_and_checks_nested_token(self):
        payload = {
            "schema": "2.0",
            "header": {"event_type": "im.message.receive_v1", "token": BOT_TOKEN},
            "event": {},
        }
        raw_body, headers = encrypted_request(payload)

        response = make_encrypted_client().post(
            "/webhook/feishu/bot_0", content=raw_body, headers=headers
        )

        assert response.status_code == 200
        assert response.json() == {"code": 0, "msg": "success"}

    def test_missing_or_invalid_signature_is_rejected(self):
        payload = {"type": "im.message.receive_v1", "token": BOT_TOKEN, "event": {}}
        raw_body, headers = encrypted_request(payload)
        client = make_encrypted_client()

        missing = client.post(
            "/webhook/feishu/bot_0",
            content=raw_body,
            headers={"content-type": "application/json"},
        )
        headers["X-Lark-Signature"] = "0" * 64
        invalid = client.post("/webhook/feishu/bot_0", content=raw_body, headers=headers)

        assert missing.status_code == invalid.status_code == 401

    def test_signature_older_than_300_seconds_is_rejected(self):
        payload = {"type": "im.message.receive_v1", "token": BOT_TOKEN, "event": {}}
        raw_body, headers = encrypted_request(payload, timestamp=str(int(time.time()) - 301))

        response = make_encrypted_client().post(
            "/webhook/feishu/bot_0", content=raw_body, headers=headers
        )

        assert response.status_code == 401

    def test_encrypted_payload_without_key_is_rejected(self):
        payload = {"encrypt": "not-a-valid-envelope"}

        response = make_client().post("/webhook/feishu/bot_0", json=payload)

        assert response.status_code == 401

    def test_encrypted_url_challenge_is_decrypted_and_token_checked(self):
        payload = {
            "type": "url_verification",
            "token": BOT_TOKEN,
            "challenge": "challenge-test",
        }
        raw_body, headers = encrypted_request(payload)

        response = make_encrypted_client().post(
            "/webhook/feishu/bot_0", content=raw_body, headers=headers
        )

        assert response.status_code == 200
        assert response.json() == {"challenge": "challenge-test"}

    def test_encrypted_v2_user_message_reaches_gateway(self, monkeypatch):
        from agents_debate.core.message_gateway import MessageGateway
        from agents_debate.server import webhook_server

        received = []
        gateway = MessageGateway()
        monkeypatch.setattr(
            gateway,
            "request_interrupt",
            lambda message, *args, **kwargs: received.append(message),
        )
        monkeypatch.setattr(webhook_server, "get_message_gateway", lambda: gateway)
        payload = {
            "schema": "2.0",
            "header": {"event_type": "im.message.receive_v1", "token": BOT_TOKEN},
            "event": {
                "sender": {"sender_id": {"open_id": "user"}, "sender_type": "user"},
                "chat": {"chat_id": "test-chat"},
                "message": {
                    "message_type": "text",
                    "content": json.dumps({"text": "encrypted v2 test"}),
                },
            },
        }
        raw_body, headers = encrypted_request(payload)

        response = make_encrypted_client().post(
            "/webhook/feishu/bot_0", content=raw_body, headers=headers
        )

        assert response.status_code == 200
        assert received == ["encrypted v2 test"]

    def test_malformed_token_shape_is_rejected_without_server_error(self):
        response = make_client().post(
            "/webhook/feishu/bot_0",
            json={"header": {"token": {"unexpected": "object"}}, **MESSAGE_EVENT},
        )

        assert response.status_code == 401

    def test_token_is_bound_to_its_bot_id(self):
        manager = MultiFeishuBotManager(
            [
                {
                    "app_id": "cli_one",
                    "app_secret": "secret-one",
                    "verification_token": BOT_TOKEN,
                },
                {
                    "app_id": "cli_two",
                    "app_secret": "secret-two",
                    "verification_token": "other-verification-token",
                },
            ]
        )
        client = TestClient(create_app(bot_manager=manager, control_token=CONTROL_TOKEN))

        wrong_bot = client.post("/webhook/feishu/bot_1", json={**MESSAGE_EVENT, "token": BOT_TOKEN})
        correct_bot = client.post(
            "/webhook/feishu/bot_1",
            json={**MESSAGE_EVENT, "token": "other-verification-token"},
        )

        assert wrong_bot.status_code == 401
        assert correct_bot.status_code == 200

    def test_verification_token_falls_back_to_bot_environment_variable(self, monkeypatch):
        monkeypatch.setenv("FEISHU_VERIFICATION_TOKEN_1", "from-env")
        manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])
        client = TestClient(create_app(bot_manager=manager, control_token=CONTROL_TOKEN))

        assert client.post("/webhook/feishu/bot_0", json=MESSAGE_EVENT).status_code == 401
        accepted = client.post("/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": "from-env"})
        assert accepted.status_code == 200

    def test_url_verification_still_needs_the_token(self):
        client = make_client()
        challenge = {"type": "url_verification", "challenge": "abc"}
        assert client.post("/webhook/feishu/bot_0", json=challenge).status_code == 401
        response = client.post("/webhook/feishu/bot_0", json={**challenge, "token": BOT_TOKEN})
        assert response.json()["challenge"] == "abc"

    def test_bot_without_a_configured_token_passes_when_strict_mode_is_off(self):
        """Only tests turn strict mode off; run_server never does."""
        client = make_client(bot_token=None)
        assert client.post("/webhook/feishu/bot_0", json=MESSAGE_EVENT).status_code == 200

    def test_unknown_bot_is_404(self):
        response = make_client().post("/webhook/feishu/bot_9", json=MESSAGE_EVENT)
        assert response.status_code == 404


class TestControlPlane:
    @pytest.mark.parametrize("route", CONTROL_ROUTES)
    def test_missing_secret_is_rejected(self, route):
        assert make_client().post(route).status_code == 401

    @pytest.mark.parametrize("route", CONTROL_ROUTES)
    def test_wrong_secret_is_rejected(self, route):
        response = make_client().post(route, headers={"X-Debate-Token": "wrong"})
        assert response.status_code == 401

    def test_non_ascii_secret_is_rejected_without_server_error(self):
        response = make_client().get("/api/status", headers={"X-Debate-Token": b"\xff"})

        assert response.status_code == 401

    @pytest.mark.parametrize("route", CONTROL_ROUTES)
    def test_correct_secret_is_accepted(self, route, live_debate):
        response = make_client().post(route, headers={"X-Debate-Token": CONTROL_TOKEN})
        assert response.status_code == 200

    @pytest.mark.parametrize("route", CONTROL_ROUTES)
    def test_no_live_debate_is_409_and_leaves_no_sticky_flag(self, route):
        """R6: a stop with no debate running answered 200 and stayed set forever."""
        headers = {"X-Debate-Token": CONTROL_TOKEN}
        response = make_client().post(route, headers=headers)

        assert response.status_code == 409
        assert response.json()["detail"] == "no_active_debate"
        gateway = get_message_gateway()
        assert gateway.check_stop() is False
        assert gateway.get_status()["paused"] is False

    def test_two_live_debates_are_ambiguous_and_neither_is_stopped(self):
        first, second = MessageGateway(), MessageGateway()
        begin_debate(first)
        begin_debate(second)

        response = make_client().post(
            "/api/control/stop", headers={"X-Debate-Token": CONTROL_TOKEN}
        )

        assert response.status_code == 409
        assert response.json()["detail"] == "multiple_active_debates"
        assert first.check_stop() is False and second.check_stop() is False

    def test_ended_debate_is_reset_and_no_longer_controllable(self, live_debate):
        headers = {"X-Debate-Token": CONTROL_TOKEN}
        client = make_client()
        assert client.post("/api/control/stop", headers=headers).status_code == 200
        assert live_debate.check_stop() is True

        end_debate(live_debate)

        assert live_debate.check_stop() is False
        assert get_message_gateway() is not live_debate
        assert client.post("/api/control/stop", headers=headers).status_code == 409

    def test_status_route_is_guarded(self):
        client = make_client()
        assert client.get("/api/status").status_code == 401
        assert (
            client.get("/api/status", headers={"X-Debate-Token": CONTROL_TOKEN}).status_code == 200
        )

    def test_unset_secret_disables_rather_than_opens(self):
        """Fail closed: no DEBATE_CONTROL_TOKEN means 503, not an open door."""
        client = make_client(control_token="")
        for route in CONTROL_ROUTES:
            assert client.post(route).status_code == 503
        assert client.get("/api/status").status_code == 503

    def test_secret_can_come_from_the_environment(self, monkeypatch, live_debate):
        monkeypatch.setenv("DEBATE_CONTROL_TOKEN", "from-env")
        manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])
        client = TestClient(create_app(bot_manager=manager))
        assert client.post("/api/control/stop").status_code == 401
        assert (
            client.post("/api/control/stop", headers={"X-Debate-Token": "from-env"}).status_code
            == 200
        )

    def test_rotated_control_token_rejects_old_value_without_logging_tokens(self, capsys, caplog):
        manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])
        old_token = "old-control-test-token"
        new_token = "new-control-test-token"
        old_client = TestClient(
            create_app(
                bot_manager=manager,
                control_token=old_token,
                strict_bot_tokens=False,
            )
        )
        new_client = TestClient(
            create_app(
                bot_manager=manager,
                control_token=new_token,
                strict_bot_tokens=False,
            )
        )

        assert (
            old_client.get("/api/status", headers={"X-Debate-Token": old_token}).status_code == 200
        )
        rejected = new_client.get("/api/status", headers={"X-Debate-Token": old_token})
        accepted = new_client.get("/api/status", headers={"X-Debate-Token": new_token})
        captured = capsys.readouterr()
        output = captured.out + captured.err + caplog.text

        assert rejected.status_code == 401
        assert old_token not in rejected.text
        assert new_token not in rejected.text
        assert accepted.status_code == 200
        assert old_token not in output
        assert new_token not in output

    def test_rotated_webhook_token_rejects_old_value_without_logging_tokens(self, capsys, caplog):
        old_token = "old-webhook-test-token"
        new_token = "new-webhook-test-token"
        old_client = make_client(bot_token=old_token)
        new_client = make_client(bot_token=new_token)

        assert (
            old_client.post(
                "/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": old_token}
            ).status_code
            == 200
        )
        rejected = new_client.post(
            "/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": old_token}
        )
        accepted = new_client.post(
            "/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": new_token}
        )
        captured = capsys.readouterr()
        output = captured.out + captured.err + caplog.text

        assert rejected.status_code == 401
        assert old_token not in rejected.text
        assert new_token not in rejected.text
        assert accepted.status_code == 200
        assert old_token not in output
        assert new_token not in output


class TestUnauthenticatedRoutes:
    def test_health_and_root_stay_open(self):
        client = make_client()
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 200


class TestTokenlessBotsFailClosedWhenExposed:
    """Review 2026-10-04 H-06: off-loopback, a token-less bot is an open door."""

    def make_strict_client(self, *, bot_token=None):
        config = {"app_id": "cli_test", "app_secret": "secret"}
        if bot_token:
            config["verification_token"] = bot_token
        manager = MultiFeishuBotManager([config])
        return TestClient(
            create_app(bot_manager=manager, control_token="c", strict_bot_tokens=True)
        )

    def test_event_is_503_for_a_tokenless_bot(self):
        client = self.make_strict_client()
        assert client.post("/webhook/feishu/bot_0", json=MESSAGE_EVENT).status_code == 503

    def test_strict_url_verification_fails_closed_without_configured_token(self):
        client = self.make_strict_client()
        challenge = {"type": "url_verification", "challenge": "abc"}
        response = client.post("/webhook/feishu/bot_0", json=challenge)
        assert response.status_code == 503

    def test_tokened_bot_unaffected_by_strict_mode(self):
        client = self.make_strict_client(bot_token=BOT_TOKEN)
        event = {**MESSAGE_EVENT, "token": BOT_TOKEN}
        assert client.post("/webhook/feishu/bot_0", json=event).status_code == 200


class TestEventDelivery:
    """Review L-14: auth-green must also mean delivery-green."""

    def test_realistic_message_event_lands_in_the_gateway(self):
        from agents_debate.core.message_gateway import (
            get_message_gateway,
            reset_message_gateway,
        )

        reset_message_gateway()
        gateway = get_message_gateway()
        event = {
            "type": "im.message.receive_v1",
            "token": BOT_TOKEN,
            "event": {
                "sender": {"sender_id": {"open_id": "ou_user"}, "sender_type": "user"},
                "chat": {"chat_id": "oc_test"},
                "message": {
                    "message_type": "text",
                    "content": json.dumps({"text": "please address the cost question"}),
                },
            },
        }
        response = make_client().post("/webhook/feishu/bot_0", json=event)
        assert response.status_code == 200
        interrupt = gateway.check_interrupt()
        assert interrupt is not None
        assert "cost question" in interrupt.get("message", "")


class TestControlResumeBodyGuard:
    """Review 2026-10-04: /api/control/resume crashed with a 500 on any
    request whose body was not a JSON object; callers legitimately send an
    empty body when they just want to resume."""

    def test_resume_without_body_resumes(self, live_debate):
        client = make_client()
        response = client.post("/api/control/resume", headers={"X-Debate-Token": CONTROL_TOKEN})
        assert response.status_code == 200
        assert response.json()["status"] == "resume_requested"

    @pytest.mark.parametrize("body", ["[1, 2]", "{not json", '{"message": 5}'])
    def test_resume_with_non_object_body_is_422(self, live_debate, body):
        # Review DIFC-11: a malformed body used to be ignored with 200.
        client = make_client()
        response = client.post(
            "/api/control/resume",
            content=body,
            headers={"X-Debate-Token": CONTROL_TOKEN},
        )
        assert response.status_code == 422

    def test_resume_with_overlong_message_is_413_not_cut(self, live_debate):
        client = make_client()
        response = client.post(
            "/api/control/resume",
            json={"message": "x" * (MAX_INTERRUPT_CHARS + 1)},
            headers={"X-Debate-Token": CONTROL_TOKEN},
        )
        assert response.status_code == 413

    def test_resume_accepts_bearer_token(self, live_debate):
        client = make_client()
        response = client.post(
            "/api/control/resume", headers={"Authorization": f"Bearer {CONTROL_TOKEN}"}
        )
        assert response.status_code == 200

    def test_resume_passes_message_through(self, live_debate):
        client = make_client()
        response = client.post(
            "/api/control/resume",
            json={"message": "please continue"},
            headers={"X-Debate-Token": CONTROL_TOKEN},
        )
        assert response.status_code == 200
        assert response.json()["message"] == "please continue"
