"""Offline contract checks for the Feishu long-poll HTTP client."""

import pytest

requests = pytest.importorskip("requests", reason="long-poll HTTP contract needs requests")

from agents_debate.providers import feishu_longpoll_client  # noqa: E402


class JsonResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def test_access_token_is_cached_until_expiry_and_requests_are_bounded(monkeypatch):
    calls = []

    def post(url, *, json, timeout):
        calls.append((url, json, timeout))
        return JsonResponse(
            {"code": 0, "tenant_access_token": f"token-{len(calls)}", "expires_in": 3600}
        )

    monkeypatch.setattr(feishu_longpoll_client.requests, "post", post)
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli-test", app_secret="synthetic")

    assert client._get_access_token() == "token-1"
    assert client._get_access_token() == "token-1"
    client.token_expires_at = 0
    assert client._get_access_token() == "token-2"

    assert len(calls) == 2
    assert all(call[2] == feishu_longpoll_client.REQUEST_TIMEOUT for call in calls)
    assert calls[0][1] == {"app_id": "cli-test", "app_secret": "synthetic"}


def test_message_history_follows_page_tokens_and_stops_at_last_page(monkeypatch):
    pages = [
        {
            "code": 0,
            "data": {
                "items": [{"message_id": "m1"}, {"message_id": "m2"}],
                "has_more": True,
                "page_token": "next-page",
            },
        },
        {
            "code": 0,
            "data": {"items": [{"message_id": "m3"}], "has_more": False},
        },
    ]
    calls = []

    def get(url, *, headers, params, timeout):
        calls.append((url, headers, params, timeout))
        return JsonResponse(pages.pop(0))

    monkeypatch.setattr(feishu_longpoll_client.requests, "get", get)
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli-test", app_secret="synthetic")
    client.access_token = "synthetic-token"
    client.token_expires_at = float("inf")

    messages = client._get_message_history("chat-test")

    assert [message["message_id"] for message in messages] == ["m1", "m2", "m3"]
    assert len(calls) == 2
    assert "page_token" not in calls[0][2]
    assert calls[1][2]["page_token"] == "next-page"
    assert all(call[3] == feishu_longpoll_client.REQUEST_TIMEOUT for call in calls)


def test_message_history_api_error_is_not_reported_as_empty_success(monkeypatch):
    monkeypatch.setattr(
        feishu_longpoll_client.requests,
        "get",
        lambda *_args, **_kwargs: JsonResponse({"code": 230002, "msg": "rate limited"}),
    )
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli-test", app_secret="synthetic")
    client.access_token = "synthetic-token"
    client.token_expires_at = float("inf")

    with pytest.raises(RuntimeError, match=r"message history request failed \(code 230002\)"):
        client._get_message_history("chat-test")


def test_longpoll_recovers_after_expired_token_and_processes_messages(monkeypatch):
    get_calls = []
    token_calls = []
    handled = []
    sleeps = []
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli-test", app_secret="synthetic")
    client.access_token = "expired-token"
    client.token_expires_at = float("inf")

    def fake_post(url, *, json, timeout):
        token_calls.append((url, timeout))
        return JsonResponse({"code": 0, "tenant_access_token": "fresh-token", "expires_in": 3600})

    def fake_get(url, *, headers, params, timeout):
        get_calls.append((headers["Authorization"], timeout))
        if len(get_calls) == 1:
            return JsonResponse({"code": 99991663, "msg": "expired"})
        client.running = False
        return JsonResponse({"code": 0, "data": {"items": [{"message_id": "recovered-message"}]}})

    monkeypatch.setattr(feishu_longpoll_client.requests, "post", fake_post)
    monkeypatch.setattr(feishu_longpoll_client.requests, "get", fake_get)
    monkeypatch.setattr(feishu_longpoll_client.time, "sleep", sleeps.append)
    monkeypatch.setattr(client, "_handle_message", handled.append)

    client.start_polling("chat-test", poll_interval=0, ignore_history=False)

    assert [call[0] for call in get_calls] == ["Bearer expired-token", "Bearer fresh-token"]
    assert len(token_calls) == 1
    assert handled == [{"message_id": "recovered-message"}]
    assert client.consecutive_poll_failures == 0
    assert sleeps == [5, 0]


def test_longpoll_recovers_after_http_400_expired_token(monkeypatch):
    import requests

    token_calls = []
    get_calls = []
    handled = []
    sleeps = []
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli-test", app_secret="synthetic")
    client.access_token = "expired-token"
    client.token_expires_at = float("inf")

    def fake_post(url, *, json, timeout):
        token_calls.append((url, timeout))
        return JsonResponse({"code": 0, "tenant_access_token": "fresh-token", "expires_in": 3600})

    class ExpiredToken(JsonResponse):
        def raise_for_status(self):
            raise requests.exceptions.HTTPError("400 invalid access token")

    def fake_get(url, *, headers, params, timeout):
        get_calls.append(headers["Authorization"])
        if len(get_calls) == 1:
            return ExpiredToken({"code": 99991663, "msg": "token expired"})
        client.running = False
        return JsonResponse({"code": 0, "data": {"items": [{"message_id": "after-refresh"}]}})

    monkeypatch.setattr(feishu_longpoll_client.requests, "post", fake_post)
    monkeypatch.setattr(feishu_longpoll_client.requests, "get", fake_get)
    monkeypatch.setattr(feishu_longpoll_client.time, "sleep", sleeps.append)
    monkeypatch.setattr(client, "_handle_message", handled.append)

    client.start_polling("chat-test", poll_interval=0, ignore_history=False)

    assert len(token_calls) == 1
    assert get_calls == ["Bearer expired-token", "Bearer fresh-token"]
    assert handled == [{"message_id": "after-refresh"}]
    assert client.consecutive_poll_failures == 0
    assert sleeps == [5, 0]


def test_longpoll_recovers_after_http_503(monkeypatch):
    import requests

    get_calls = []
    handled = []
    sleeps = []
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli-test", app_secret="synthetic")
    client.access_token = "synthetic-token"
    client.token_expires_at = float("inf")

    class ServiceUnavailable(JsonResponse):
        def raise_for_status(self):
            raise requests.exceptions.HTTPError("503 service unavailable")

    def fake_get(url, *, headers, params, timeout):
        get_calls.append(timeout)
        if len(get_calls) == 1:
            return ServiceUnavailable({"code": 0})
        client.running = False
        return JsonResponse({"code": 0, "data": {"items": [{"message_id": "after-outage"}]}})

    monkeypatch.setattr(feishu_longpoll_client.requests, "get", fake_get)
    monkeypatch.setattr(feishu_longpoll_client.time, "sleep", sleeps.append)
    monkeypatch.setattr(client, "_handle_message", handled.append)

    client.start_polling("chat-test", poll_interval=0, ignore_history=False)

    assert len(get_calls) == 2
    assert handled == [{"message_id": "after-outage"}]
    assert client.consecutive_poll_failures == 0
    assert sleeps == [5, 0]


def test_longpoll_uses_overlapping_second_precision_history_window(monkeypatch):
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli-test", app_secret="synthetic")
    starts = []
    clock = iter((1000.0, 1000.0, 1000.5, 1001.0))

    def fetch(_chat_id, start_time):
        starts.append(start_time)
        if len(starts) == 2:
            client.running = False
        return []

    monkeypatch.setattr(feishu_longpoll_client.time, "time", lambda: next(clock))
    monkeypatch.setattr(feishu_longpoll_client.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(client, "_get_message_history", fetch)

    client.start_polling("chat-test", poll_interval=1, ignore_history=True)

    assert starts == ["998", "998"]
    assert all(len(start) <= 10 for start in starts)
