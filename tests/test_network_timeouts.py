"""Every network call on the ingest path carries a timeout.

Review 2026-10-04 H-08/REL-01: `requests` has no default timeout, so a
half-open socket froze the long-poll thread with no exception — interrupts
died silently. These are contract tests: each call site must pass a timeout
kwarg (they did not before), and the poll loop must treat Timeout as
recoverable with a visible failure count.
"""

import pytest

requests = pytest.importorskip("requests", reason="timeout contract needs requests")

from agents_debate.providers import feishu_longpoll_client, feishu_provider  # noqa: E402


class _Capture:
    def __init__(self):
        self.calls = []

    def __call__(self, *args, **kwargs):
        self.calls.append(kwargs)
        raise requests.exceptions.Timeout("simulated")


def test_longpoll_token_fetch_carries_a_timeout(monkeypatch):
    capture = _Capture()
    monkeypatch.setattr(feishu_longpoll_client.requests, "post", capture)
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli", app_secret="sec")
    with pytest.raises(requests.exceptions.Timeout):
        client._get_access_token()
    assert capture.calls and "timeout" in capture.calls[0], "token POST must pass a timeout"


def test_longpoll_rejects_success_response_without_access_token(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"code": 0, "expires_in": 7200}

    monkeypatch.setattr(feishu_longpoll_client.requests, "post", lambda *a, **k: Response())
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli", app_secret="sec")

    with pytest.raises(ValueError, match="tenant_access_token"):
        client._get_access_token()


def test_longpoll_history_fetch_carries_a_timeout(monkeypatch):
    capture = _Capture()
    monkeypatch.setattr(feishu_longpoll_client.requests, "get", capture)
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli", app_secret="sec")
    client.access_token = "tok"
    client.token_expires_at = float("inf")
    with pytest.raises(requests.exceptions.Timeout):
        client._get_message_history("oc")
    assert capture.calls and "timeout" in capture.calls[0], "history GET must pass a timeout"


def test_bot_token_fetch_carries_a_timeout(monkeypatch):
    capture = _Capture()
    monkeypatch.setattr(feishu_provider.requests, "post", capture)
    bot = feishu_provider.FeishuBotProvider(app_id="cli", app_secret="sec")
    with pytest.raises(requests.exceptions.Timeout):
        bot._get_access_token()
    assert capture.calls and "timeout" in capture.calls[0]


def test_poll_loop_counts_consecutive_timeouts_and_keeps_going(monkeypatch):
    """A Timeout is a recoverable iteration, and the wedge becomes visible."""
    client = feishu_longpoll_client.FeishuLongPollClient(app_id="cli", app_secret="sec")
    client.access_token = "tok"
    client.token_expires_at = float("inf")

    state = {"fetches": 0}

    def flaky_fetch(*args, **kwargs):
        state["fetches"] += 1
        if state["fetches"] <= 2:
            raise requests.exceptions.Timeout("simulated wedge")
        client.running = False  # end the loop on the first success
        return []

    monkeypatch.setattr(client, "_get_message_history", flaky_fetch)
    sleeps = []
    monkeypatch.setattr(feishu_longpoll_client.time, "sleep", lambda s: sleeps.append(s))

    client.start_polling("oc", poll_interval=0)

    assert state["fetches"] == 3, "the loop must recover from a Timeout, not die"
    assert client.consecutive_poll_failures == 0, "a success resets the failure count"
