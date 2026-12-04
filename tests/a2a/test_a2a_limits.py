"""The A2A client against hostile or broken hosts (tier 1, loopback; review findings W9-01,
W9-05, W9-06).

Every exchange ends at its wall-clock limit, however slowly the host feeds the headers or the
body (a socket timeout alone bounds each ``recv`` only). A card of the wrong shape is
``AGENT_CARD_INVALID``, never a crash. A credential that is no valid header value is refused at
registration, and a bad header value is never reported as a timeout.
"""

import json
import socket
import threading
import time

import pytest
from pydantic import ValidationError

from agents_debate.errors import ApiError
from agents_debate.providers import a2a
from agents_debate.service.agents import AgentRequest, pinned_card


def drip(payload: bytes, scheme: str, gap: float = 0.3):
    """A loopback host that sends ``payload`` one byte every ``gap`` seconds; ``(url, stop)``."""
    listener = socket.create_server(("127.0.0.1", 0))
    done = threading.Event()

    def serve() -> None:
        conn, _ = listener.accept()
        with conn:
            conn.recv(65536)
            for byte in payload:
                if done.wait(gap):
                    return
                try:
                    conn.sendall(bytes([byte]))
                except OSError:
                    return

    threading.Thread(target=serve, daemon=True).start()
    return f"{scheme}://127.0.0.1:{listener.getsockname()[1]}/card", done.set


@pytest.mark.parametrize(
    ("scheme", "payload"),
    [("http", b"HTTP/1.1 200 OK\r\nContent-Length: 20\r\n\r\n" + b"x" * 20),  # a slow body
     ("http", b"HTTP/1.1 200 OK\r\nX-Slow: " + b"y" * 60 + b"\r\n\r\n{}"),  # slow headers
     ("https", b"\x16\x03\x03\x40\x00" + b"\x00" * 60)],  # a slow TLS handshake record
)  # fmt: skip
def test_a_host_that_dribbles_its_answer_is_cut_off_at_the_limit(monkeypatch, scheme, payload):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    url, stop = drip(payload, scheme)
    started = time.monotonic()
    try:
        with pytest.raises(a2a.A2AError) as ended:
            a2a.request("GET", url, seconds=1.0)
    finally:
        stop()
    assert ended.value.code == "AGENT_TIMEOUT"
    assert time.monotonic() - started < 1.6


def serve_card(card: object) -> str:
    """A loopback host that answers every request with ``card`` as JSON (or bytes as they are)."""
    body = card if isinstance(card, bytes) else json.dumps(card).encode()
    listener = socket.create_server(("127.0.0.1", 0))

    def serve() -> None:
        while True:
            conn, _ = listener.accept()
            with conn:
                conn.recv(65536)
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(body) + body)

    threading.Thread(target=serve, daemon=True).start()
    return f"http://127.0.0.1:{listener.getsockname()[1]}/card"


GOOD = {"supportedInterfaces": [{"url": "http://127.0.0.1/a2a", "protocolBinding": "HTTP+JSON",
                                 "protocolVersion": "1.0"}]}  # fmt: skip


@pytest.mark.parametrize(
    "card",
    [GOOD | {"securitySchemes": {"x": "bearer"}},
     GOOD | {"securitySchemes": {"x": {"httpAuthSecurityScheme": ["bearer"]}}},
     {"supportedInterfaces": 7},
     GOOD | {"name": "nul \u0000 inside"},
     GOOD | {"pad": [0] * 100_000},  # under the wire cap, over the column's
     b'{"supportedInterfaces": [], "n": NaN}',
     # small on the wire, but jsonb prints each in full: over the column's CHECK, not a 500
     *(pytest.param(json.dumps(GOOD)[:-1].encode() + b', "n": [' + b",".join([n] * 1000)
                    + b"]}", id=n.decode()) for n in (b"1e300", b"1e-300"))],
)  # fmt: skip
def test_a_card_of_the_wrong_shape_is_invalid_not_a_crash(monkeypatch, card):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    if isinstance(card, dict) and "pad" in card:  # compact on the wire, spaced as jsonb text
        card = json.dumps(card, separators=(",", ":")).encode()
        assert len(card) <= a2a.MAX_BYTES
    with pytest.raises(ApiError) as refused:
        pinned_card(serve_card(card))
    assert refused.value.code == "AGENT_CARD_INVALID"


@pytest.mark.parametrize("credential", ["token\n", "token\r\nX-Evil: 1", "令牌", "two words"])
def test_a_credential_must_be_visible_ascii(credential):
    with pytest.raises(ValidationError):
        AgentRequest(name="remote", kind="a2a", card_url="https://agent.example",
                     credential=credential)  # fmt: skip
    assert AgentRequest(name="remote", kind="a2a", card_url="https://agent.example",
                        credential="tok-EN_1.2~x/y+z=")  # fmt: skip


def test_a_header_value_http_cannot_send_is_auth_not_a_timeout(monkeypatch):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    url = serve_card(GOOD)
    for value in ("token\nX-Evil: 1", "令牌"):
        with pytest.raises(a2a.A2AError) as refused:
            a2a.request("GET", url, headers={"Authorization": f"Bearer {value}"})
        assert (refused.value.code, refused.value.reason) == ("AGENT_AUTH", "header_value")
