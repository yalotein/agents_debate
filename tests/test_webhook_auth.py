"""Webhook and control-plane authentication.

Before these tests: the Feishu webhook verified its token only when the
caller chose to send one, and /api/control/* had no authentication at all
while the server bound 0.0.0.0. Both let a stranger stop a debate and inject
text that the next tool-enabled agent reads.
"""

import pytest

fastapi = pytest.importorskip("fastapi", reason="webhook server needs fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from agents_debate.providers.feishu_provider import MultiFeishuBotManager  # noqa: E402
from agents_debate.server.webhook_server import create_app  # noqa: E402

BOT_TOKEN = "verification-token"
CONTROL_TOKEN = "control-token"
MESSAGE_EVENT = {"type": "im.message.receive_v1", "event": {}}
CONTROL_ROUTES = ["/api/control/pause", "/api/control/stop"]


@pytest.fixture(autouse=True)
def _no_ambient_control_token(monkeypatch):
    monkeypatch.delenv("DEBATE_CONTROL_TOKEN", raising=False)


def make_client(*, bot_token=BOT_TOKEN, control_token=CONTROL_TOKEN):
    config = {"app_id": "cli_test", "app_secret": "secret"}
    if bot_token:
        config["verification_token"] = bot_token
    manager = MultiFeishuBotManager([config])
    return TestClient(create_app(bot_manager=manager, control_token=control_token))


class TestWebhookToken:
    def test_missing_token_is_rejected(self):
        """The old guard was `if event.token:`, so omitting it skipped auth."""
        assert make_client().post("/webhook/feishu/bot_0", json=MESSAGE_EVENT).status_code == 401

    def test_wrong_token_is_rejected(self):
        response = make_client().post(
            "/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": "wrong"}
        )
        assert response.status_code == 401

    def test_correct_token_is_accepted(self):
        response = make_client().post(
            "/webhook/feishu/bot_0", json={**MESSAGE_EVENT, "token": BOT_TOKEN}
        )
        assert response.status_code == 200

    def test_url_verification_still_needs_the_token(self):
        client = make_client()
        challenge = {"type": "url_verification", "challenge": "abc"}
        assert client.post("/webhook/feishu/bot_0", json=challenge).status_code == 401
        response = client.post("/webhook/feishu/bot_0", json={**challenge, "token": BOT_TOKEN})
        assert response.json()["challenge"] == "abc"

    def test_bot_without_a_configured_token_is_unchanged(self):
        """Auth stays opt-in; configuring nothing does not lock the operator out."""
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

    @pytest.mark.parametrize("route", CONTROL_ROUTES)
    def test_correct_secret_is_accepted(self, route):
        response = make_client().post(route, headers={"X-Debate-Token": CONTROL_TOKEN})
        assert response.status_code == 200

    def test_status_route_is_guarded(self):
        client = make_client()
        assert client.get("/api/status").status_code == 401
        assert client.get("/api/status", headers={"X-Debate-Token": CONTROL_TOKEN}).status_code == 200

    def test_unset_secret_disables_rather_than_opens(self):
        """Fail closed: no DEBATE_CONTROL_TOKEN means 503, not an open door."""
        client = make_client(control_token="")
        for route in CONTROL_ROUTES:
            assert client.post(route).status_code == 503
        assert client.get("/api/status").status_code == 503

    def test_secret_can_come_from_the_environment(self, monkeypatch):
        monkeypatch.setenv("DEBATE_CONTROL_TOKEN", "from-env")
        manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])
        client = TestClient(create_app(bot_manager=manager))
        assert client.post("/api/control/stop").status_code == 401
        assert (
            client.post("/api/control/stop", headers={"X-Debate-Token": "from-env"}).status_code
            == 200
        )


class TestUnauthenticatedRoutes:
    def test_health_and_root_stay_open(self):
        client = make_client()
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 200
