"""A Feishu send failure must not masquerade as a delivered speech.

Review 2026-10-04 H-10/CQ-02: both agent classes printed the error and
returned the response as if it had reached the group — the archived
transcript silently diverged from what the chat actually saw. Also, the
retry loop only caught RequestException, so an HTTP-200-with-error-code
skipped the backoff entirely.
"""

import pytest

from agents_debate.agents.feishu_provider_agent import (  # noqa: E402
    create_feishu_provider_agent,
)
from agents_debate.core.state import create_initial_state  # noqa: E402
from agents_debate.providers import feishu_provider  # noqa: E402
from agents_debate.providers.base import AgentResult  # noqa: E402

pytestmark = pytest.mark.usefixtures()


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_send_message_retries_api_error_codes(monkeypatch):
    """HTTP-200-with-error-code must go through the backoff loop, not escape it."""
    attempts = []

    def fake_post(url, **kwargs):
        attempts.append(url)
        if "tenant_access_token" in url:
            return _FakeResponse(
                {"code": 0, "tenant_access_token": "tok", "expire": "3600"}
            )
        if len([u for u in attempts if "message/v4/send" in u]) <= 2:
            return _FakeResponse({"code": 230002, "msg": "rate limited"})
        return _FakeResponse({"code": 0})

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    monkeypatch.setattr(feishu_provider.time, "sleep", lambda s: None)

    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    data = bot.send_message("oc_1", "hello", max_retries=3)
    assert data["code"] == 0
    sends = [u for u in attempts if "message/v4/send" in u]
    assert len(sends) == 3, "API error codes must be retried with backoff"


def test_send_message_raises_after_exhausted_retries(monkeypatch):
    def fake_post(url, **kwargs):
        if "tenant_access_token" in url:
            return _FakeResponse({"code": 0, "tenant_access_token": "tok", "expire": "3600"})
        return _FakeResponse({"code": 230002, "msg": "rate limited"})

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    monkeypatch.setattr(feishu_provider.time, "sleep", lambda s: None)

    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    with pytest.raises(Exception, match="Failed to send message"):
        bot.send_message("oc_1", "hello", max_retries=2)


def _agent_with_broken_feishu():
    agent = create_feishu_provider_agent(
        name="Bot_1",
        feishu_provider=object(),  # replaced below
        chat_id="oc_1",
        stance="support",
    )

    class _Cli:
        def call_agent(self, instruction, system_prompt=None, **kwargs):
            return AgentResult(
                success=True, result="My speech", trajectory=[], metadata={}
            )

    class _BrokenFeishu:
        def send_message(self, chat_id, content, msg_type="text", **kwargs):
            raise RuntimeError("token expired")

    agent.provider = _Cli()
    agent.feishu = _BrokenFeishu()
    return agent


def test_provider_agent_raises_when_the_group_never_heard_the_speech():
    agent = _agent_with_broken_feishu()
    state = create_initial_state("topic", [{"name": "Bot_1", "stance": "support", "role": "r", "description": ""}], {})
    with pytest.raises(RuntimeError, match="(?i)failed to send"):
        agent.generate_response(state)
