"""The A2A client against a real A2A 1.0 server built with the official SDK (tier 1, loopback).

Design 11 section 9.2: the card is pinned to its HTTP+JSON 1.x interface and bearer scheme; a
turn completes through ``message:send`` and task polls; a send that failed with a 5xx is sent
once more with the same ``messageId``; a slow task is cancelled at the deadline and reported
as ``AGENT_TIMEOUT``; a stop cancels the task in flight; a refused credential is
``AGENT_AUTH``. The egress rules: a loopback card is refused unless ``AD_A2A_ALLOW_LOOPBACK=1``,
plain HTTP likewise, a redirect is never followed and a body over 256 KiB is refused.
"""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from cryptography.fernet import Fernet

from agents_debate.providers import a2a
from tests.a2a.sdk_server import REPLY, TOKEN, Server


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    with Server() as running:
        yield running


def remote(server: Server, credential: str = TOKEN) -> a2a.Remote:
    card_url = a2a.card_url_of(server.url)
    card, _ = a2a.fetch_card(card_url)
    pinned = a2a.pin(card, card_url)
    return a2a.Remote(pinned["interface_url"], pinned["auth_scheme"], pinned["auth_header"],
                      credential)  # fmt: skip


def provider(server: Server, deadline: float = 30) -> a2a.A2AProvider:
    made = a2a.A2AProvider()
    made.remote, made.deadline_s = remote(server), deadline
    made.turn = lambda: {"id": "turn-1", "round": 2, "stage": "rebuttal", "debate_id": "d-1",
                         "seat_id": "s-1"}  # fmt: skip
    return made


def test_the_card_pins_the_http_json_interface_and_the_bearer_scheme(server):
    card_url = a2a.card_url_of(server.url)
    assert card_url == server.url + "/.well-known/agent-card.json"
    card, digest = a2a.fetch_card(card_url)
    assert a2a.pin(card, card_url) == {
        "interface_url": server.url, "protocol_binding": "HTTP+JSON", "protocol_version": "1.0",
        "auth_scheme": "bearer", "auth_header": "Authorization",
    }  # fmt: skip
    assert a2a.fetch_card(card_url)[1] == digest
    server.state.description = "changed"
    assert a2a.fetch_card(card_url)[1] != digest


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"supportedInterfaces": [{"url": "x", "protocolBinding": "JSONRPC",
                                   "protocolVersion": "1.0"}]}, "AGENT_PROTOCOL_UNSUPPORTED"),
        ({"supportedInterfaces": [{"url": "https://elsewhere.example/a2a",
                                   "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"}]},
         "AGENT_CARD_INVALID"),
        ({"securitySchemes": {"o": {"oauth2SecurityScheme": {}}}}, "AGENT_PROTOCOL_UNSUPPORTED"),
    ],
)  # fmt: skip
def test_a_card_without_a_usable_interface_or_scheme_is_refused(server, change, code):
    card_url = a2a.card_url_of(server.url)
    card, _ = a2a.fetch_card(card_url)
    with pytest.raises(a2a.A2AError) as refused:
        a2a.pin(card | change, card_url)
    assert refused.value.code == code


def test_a_turn_is_sent_once_and_retried_once_with_the_same_message_id(server):
    server.state.fail_next_send = True
    result = provider(server).call_agent("the debate so far", system_prompt="the rules")
    assert (result.success, result.result) == (True, REPLY)
    first, second = server.state.sends
    assert first == second  # the same message: a remote that dedupes by messageId may
    assert server.state.executed == ["turn-1"]  # the 503 came before the SDK ran it
    message = first["message"]
    assert message["messageId"] == "turn-1" and message["contextId"] == "d-1:s-1"  # per seat
    assert message["parts"] == [{"text": "the rules\n\nthe debate so far"}]
    assert message["metadata"]["agents_debate"]["stage"] == "rebuttal"
    assert first["configuration"]["returnImmediately"] is True
    assert set(server.state.auth_seen) == {f"Bearer {TOKEN}"}


def test_a_send_the_sdk_ran_but_whose_answer_was_lost_runs_twice_and_makes_one_speech(server):
    server.state.drop_after_send = True
    result = provider(server).call_agent("speak")
    assert (result.success, result.result) == (True, REPLY)
    # The official SDK does not dedupe by messageId: the lost first task ran too, unseen.
    assert server.state.executed == ["turn-1", "turn-1"]


def test_a_poll_that_fails_once_is_polled_again(server):
    server.state.fail_next_poll = True
    result = provider(server).call_agent("speak")
    assert (result.success, result.result) == (True, REPLY)
    assert server.state.cancelled == []


def test_a_task_that_waits_for_input_is_cancelled(server):
    server.state.needs_input = True
    result = provider(server).call_agent("speak")
    assert (result.success, result.error) == (False, "AGENT_NEEDS_INPUT")
    assert len(server.state.cancelled) == 1


def test_a_debate_stop_before_the_speech_is_not_lost(server):
    made = provider(server)
    made.cancel = threading.Event()
    made.cancel.set()  # the driver's stop, set before this speech began
    made.stop()
    result = made.call_agent("speak")
    assert (result.success, result.error) == (False, "STOPPED")
    assert server.state.sends == []


def test_a_slow_task_is_cancelled_at_the_deadline_and_is_a_timeout(server):
    server.state.delay = 60
    result = provider(server, deadline=2).call_agent("speak")
    assert (result.success, result.error) == (False, "AGENT_TIMEOUT")
    assert len(server.state.cancelled) == 1


def test_a_stop_cancels_the_task_in_flight(server):
    server.state.delay = 60
    made = provider(server)
    threading.Timer(0.5, made.stop).start()
    result = made.call_agent("speak")
    assert (result.success, result.error) == (False, "STOPPED")
    assert len(server.state.cancelled) == 1


def test_a_refused_credential_and_an_unbound_seat_fail_with_their_codes(server):
    assert a2a.probe(remote(server)) == (True, "")
    assert a2a.probe(remote(server, credential="wrong")) == (False, "AGENT_AUTH")
    assert a2a.A2AProvider().call_agent("speak").error == "AGENT_NOT_VERIFIED"


def test_loopback_and_plain_http_are_refused_without_the_development_switch(monkeypatch):
    monkeypatch.delenv("AD_A2A_ALLOW_LOOPBACK", raising=False)
    for url, reason in (("http://127.0.0.1:9/card", "https_required"),
                        ("https://127.0.0.1/card", "address_not_allowed"),
                        ("https://10.0.0.1/card", "address_not_allowed"),
                        ("https://[64:ff9b::a00:1]/card", "address_not_allowed"),
                        ("https://example.com:8443/card", "port_not_allowed")):  # fmt: skip
        with pytest.raises(a2a.A2AError) as refused:
            a2a.fetch_card(url)
        assert (refused.value.code, refused.value.reason) == ("AGENT_UNREACHABLE", reason), url


class _Odd(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:9/elsewhere")
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"pad": "' + b"x" * (a2a.MAX_BYTES + 10) + b'"}')

    def log_message(self, *_args):
        pass


def test_a_redirect_is_not_followed_and_a_large_body_is_refused(monkeypatch):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    odd = ThreadingHTTPServer(("127.0.0.1", 0), _Odd)
    threading.Thread(target=odd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{odd.server_address[1]}"
    try:
        for path, code, reason in (("/redirect", "AGENT_UNREACHABLE", "redirect"),
                                   ("/large", "AGENT_FAILED", "too_large")):  # fmt: skip
            with pytest.raises(a2a.A2AError) as refused:
                a2a.fetch_card(base + path)
            assert (refused.value.code, refused.value.reason) == (code, reason)
    finally:
        odd.shutdown()


def test_a_credential_the_runners_key_cannot_open_fails_its_turns_as_auth(monkeypatch):
    from agents_debate.runner.seats import bind

    monkeypatch.setenv("AD_SECRET_KEY", Fernet.generate_key().decode())
    sealed = a2a.seal("throwaway-credential")
    monkeypatch.setenv("AD_SECRET_KEY", Fernet.generate_key().decode())  # not the API's key
    made = a2a.A2AProvider()
    bind(made, ("https://agent.example", "bearer", "Authorization", sealed, "a-1", "w-1"), "s-1")
    assert (made.remote, made.call_agent("speak").error) == (None, "AGENT_AUTH")


def test_a_credential_is_sealed_with_the_secret_key_and_never_shown(monkeypatch):
    monkeypatch.setenv("AD_SECRET_KEY", Fernet.generate_key().decode())
    sealed = a2a.seal("throwaway-credential")
    assert b"throwaway-credential" not in sealed and a2a.unseal(sealed) == "throwaway-credential"
    shown = repr(a2a.Remote("https://agent.example", "bearer", "Authorization", "throwaway"))
    assert "throwaway" not in shown
    monkeypatch.setenv("AD_SECRET_KEY", Fernet.generate_key().decode())
    with pytest.raises(a2a.A2AError) as refused:
        a2a.unseal(sealed)
    assert refused.value.code == "AGENT_AUTH"
    monkeypatch.delenv("AD_SECRET_KEY")
    with pytest.raises(a2a.A2AError):
        a2a.seal("x")
