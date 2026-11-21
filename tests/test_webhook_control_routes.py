"""Control routes: no live debate is 409, and the resume body guard (Bearer, 422, 413).

Moved out of test_webhook_auth.py to keep that file under 500 lines.
"""

import pytest

pytest.importorskip("fastapi", reason="webhook server needs fastapi")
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

CONTROL_TOKEN = "control-token"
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


def make_client():
    manager = MultiFeishuBotManager([{"app_id": "cli_test", "app_secret": "secret"}])
    return TestClient(
        create_app(bot_manager=manager, control_token=CONTROL_TOKEN, strict_bot_tokens=False)
    )


class TestNoLiveDebate:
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
