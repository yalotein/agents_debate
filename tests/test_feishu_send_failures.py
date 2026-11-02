"""A Feishu send failure must not masquerade as a delivered speech.

Review 2026-10-04 H-10/CQ-02: both agent classes printed the error and
returned the response as if it had reached the group — the archived
transcript silently diverged from what the chat actually saw. Also, the
retry loop only caught RequestException, so an HTTP-200-with-error-code
skipped the backoff entirely.
"""

import pytest
import json

from agents_debate.agents.feishu_provider_agent import (  # noqa: E402
    create_feishu_provider_agent,
)
from agents_debate.core.state import create_initial_state  # noqa: E402
from agents_debate.providers import feishu_provider  # noqa: E402
from agents_debate.providers.base import AgentResult  # noqa: E402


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
            return _FakeResponse({"code": 0, "tenant_access_token": "tok", "expire": "3600"})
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
    with pytest.raises(Exception, match="Feishu send failed after retries"):
        bot.send_message("oc_1", "hello", max_retries=2)


def test_send_message_refreshes_an_expired_tenant_token(monkeypatch):
    token_calls = []
    send_tokens = []

    def fake_post(url, **kwargs):
        if "tenant_access_token" in url:
            token_calls.append(1)
            return _FakeResponse(
                {"code": 0, "tenant_access_token": f"tok-{len(token_calls)}", "expires_in": 3600}
            )
        send_tokens.append(kwargs["headers"]["Authorization"])
        if len(send_tokens) == 1:
            return _FakeResponse({"code": 99991663, "msg": "token expired"})
        return _FakeResponse({"code": 0})

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    monkeypatch.setattr(feishu_provider.time, "sleep", lambda _seconds: None)

    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    result = bot.send_message("oc_1", "hello", max_retries=2)

    assert result["code"] == 0
    assert token_calls == [1, 1]
    assert send_tokens == ["Bearer tok-1", "Bearer tok-2"]


def test_send_message_refreshes_token_from_http_400_invalid_token_response(monkeypatch):
    token_calls = []
    send_tokens = []

    class Response(_FakeResponse):
        def __init__(self, payload, status_code=200):
            super().__init__(payload)
            self.status_code = status_code

        def raise_for_status(self):
            if self.status_code >= 400:
                import requests

                raise requests.exceptions.HTTPError("invalid access token")

    def fake_post(url, **kwargs):
        if "tenant_access_token" in url:
            token_calls.append(1)
            return Response(
                {"code": 0, "tenant_access_token": f"tok-{len(token_calls)}", "expires_in": 3600}
            )
        send_tokens.append(kwargs["headers"]["Authorization"])
        if len(send_tokens) == 1:
            return Response({"code": 99991663, "msg": "token expired"}, status_code=400)
        return Response({"code": 0})

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    monkeypatch.setattr(feishu_provider.time, "sleep", lambda _seconds: None)

    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    result = bot.send_message("oc_1", "hello", max_retries=2)

    assert result["code"] == 0
    assert token_calls == [1, 1]
    assert send_tokens == ["Bearer tok-1", "Bearer tok-2"]


def test_send_message_bounds_retries_for_http_failures_and_network_loss(monkeypatch):
    from requests.exceptions import ConnectionError

    scenarios = [
        [429, 200],
        [503, 200],
        ["network", 200],
    ]
    for scenario in scenarios:
        attempts = []

        class Response(_FakeResponse):
            def __init__(self, status_code=200):
                super().__init__({"code": 0})
                self.status_code = status_code

            def raise_for_status(self):
                if self.status_code >= 400:
                    import requests

                    raise requests.exceptions.HTTPError("server error")

        def fake_post(url, **kwargs):
            if "tenant_access_token" in url:
                return _FakeResponse({"code": 0, "tenant_access_token": "tok", "expires_in": 3600})
            value = scenario[len(attempts)]
            attempts.append(value)
            if value == "network":
                raise ConnectionError("connection lost")
            return Response(status_code=value)

        monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
        monkeypatch.setattr(feishu_provider.time, "sleep", lambda _seconds: None)
        bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")

        assert bot.send_message("oc_1", "hello", max_retries=2)["code"] == 0
        assert len(attempts) == 2


def test_send_message_stops_after_bounded_http_retries(monkeypatch):
    attempts = []

    class Response(_FakeResponse):
        def raise_for_status(self):
            import requests

            raise requests.exceptions.HTTPError("server unavailable")

    def fake_post(url, **kwargs):
        if "tenant_access_token" in url:
            return _FakeResponse({"code": 0, "tenant_access_token": "tok", "expires_in": 3600})
        attempts.append(url)
        return Response({"code": 0})

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    monkeypatch.setattr(feishu_provider.time, "sleep", lambda _seconds: None)
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")

    with pytest.raises(RuntimeError, match="Feishu send failed after retries"):
        bot.send_message("oc_1", "hello", max_retries=3)
    assert len(attempts) == 3


def test_send_message_sends_interactive_card_payload(monkeypatch):
    payloads = []

    def fake_post(url, **kwargs):
        if "tenant_access_token" in url:
            return _FakeResponse({"code": 0, "tenant_access_token": "tok", "expires_in": 3600})
        payloads.append(kwargs["json"])
        return _FakeResponse({"code": 0})

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    card = {"header": {"title": {"tag": "plain_text", "content": "Results"}}}

    bot.send_message("oc_1", json.dumps(card), msg_type="interactive")

    assert payloads == [{"msg_type": "interactive", "chat_id": "oc_1", "card": card}]


def test_send_message_splits_oversized_text_without_breaking_utf8(monkeypatch):
    payloads = []

    def fake_post(url, **kwargs):
        if "tenant_access_token" in url:
            return _FakeResponse({"code": 0, "tenant_access_token": "tok", "expires_in": 3600})
        payloads.append(kwargs["json"])
        return _FakeResponse({"code": 0})

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    original = ("讨论🙂" * 6000) + "尾"

    bot.send_message("oc_1", original)

    chunks = [payload["content"]["text"] for payload in payloads]
    assert len(chunks) > 1
    assert "".join(chunks) == original
    assert all(len(chunk.encode("utf-8")) <= 28_000 for chunk in chunks)


def test_send_message_preserves_exact_utf8_limit_boundary(monkeypatch):
    payloads = []

    def fake_post(url, **kwargs):
        if "tenant_access_token" in url:
            return _FakeResponse({"code": 0, "tenant_access_token": "tok", "expires_in": 3600})
        payloads.append(kwargs["json"])
        return _FakeResponse({"code": 0})

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    original = ("a" * 27_999) + "🙂" + "尾"

    bot.send_message("oc_1", original)

    chunks = [payload["content"]["text"] for payload in payloads]
    assert "".join(chunks) == original
    assert len(chunks[0].encode("utf-8")) == 27_999
    assert chunks[1] == "🙂尾"
    assert all(len(chunk.encode("utf-8")) <= 28_000 for chunk in chunks)


def test_send_message_rejects_oversized_interactive_card_before_network(monkeypatch):
    calls = []
    monkeypatch.setattr(
        feishu_provider.requests, "post", lambda *args, **kwargs: calls.append(args)
    )
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    card = {"header": {"title": {"tag": "plain_text", "content": "你" * 10_000}}}

    with pytest.raises(ValueError, match="exceeds the safe Feishu message size"):
        bot.send_message("oc_1", json.dumps(card, ensure_ascii=False), msg_type="interactive")

    assert calls == []


def test_send_message_raises_when_a_later_text_chunk_fails(monkeypatch):
    sent_chunks = []

    class Response(_FakeResponse):
        def __init__(self, code=0):
            super().__init__({"code": code, "msg": "synthetic failure" if code else "ok"})

    def fake_post(url, **kwargs):
        if "tenant_access_token" in url:
            return _FakeResponse({"code": 0, "tenant_access_token": "tok", "expires_in": 3600})
        text = kwargs["json"]["content"]["text"]
        sent_chunks.append(text)
        # First chunk was accepted; every retry for the second chunk is rejected.
        return Response(0 if text.startswith("a") else 230002)

    monkeypatch.setattr(feishu_provider.requests, "post", fake_post)
    monkeypatch.setattr(feishu_provider.time, "sleep", lambda _seconds: None)
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    original = ("a" * 28_000) + ("b" * 28_000)

    with pytest.raises(RuntimeError, match="Feishu send failed after retries"):
        bot.send_message("oc_1", original, max_retries=2)

    assert sent_chunks[0] == "a" * 28_000
    assert sent_chunks[1:] == ["b" * 28_000, "b" * 28_000]


def test_token_endpoint_rejects_non_object_json(monkeypatch):
    monkeypatch.setattr(
        feishu_provider.requests, "post", lambda *_args, **_kwargs: _FakeResponse([])
    )
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")

    with pytest.raises(ValueError, match="non-object JSON"):
        bot._get_access_token()


def test_token_endpoint_requires_access_token(monkeypatch):
    monkeypatch.setattr(
        feishu_provider.requests,
        "post",
        lambda *_args, **_kwargs: _FakeResponse({"code": 0}),
    )
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")

    with pytest.raises(ValueError, match="did not include a tenant access token"):
        bot._get_access_token()


def _agent_with_broken_feishu():
    agent = create_feishu_provider_agent(
        name="Bot_1",
        feishu_provider=object(),  # replaced below
        chat_id="oc_1",
        stance="support",
    )

    class _Cli:
        def call_agent(self, instruction, system_prompt=None, **kwargs):
            return AgentResult(success=True, result="My speech", trajectory=[], metadata={})

    class _BrokenFeishu:
        def send_message(self, chat_id, content, msg_type="text", **kwargs):
            raise RuntimeError("token expired")

    agent.provider = _Cli()
    agent.feishu = _BrokenFeishu()
    return agent


def test_provider_agent_raises_when_the_group_never_heard_the_speech():
    agent = _agent_with_broken_feishu()
    state = create_initial_state(
        "topic", [{"name": "Bot_1", "stance": "support", "role": "r", "description": ""}], {}
    )
    with pytest.raises(RuntimeError, match="(?i)failed to send"):
        agent.generate_response(state)
