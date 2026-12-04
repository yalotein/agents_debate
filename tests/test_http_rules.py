"""Rules on every route (design 20 section 4.2): the 1 MiB body cap before parsing, no CORS,
``limit`` bounds, and generated routes only. The repeated create is in
``tests/service/test_debates_live.py`` (it needs the store).
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from agents_debate.faces import http
from agents_debate.faces.http import MAX_BODY_BYTES, STREAMS, TRANSPORT, create_app, proxied
from agents_debate.identity import Platform
from agents_debate.service.registry import CAPS
from tests.test_error_envelope import UUID0, closed_port, envelope

D = "/ad/v1/w/me/debates"
TWO_MIB = b"x" * (2 * MAX_BODY_BYTES)


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(Platform(f"http://127.0.0.1:{closed_port()}"))) as c:
        yield c


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", D),
        ("PATCH", f"{D}/{UUID0}"),
        ("DELETE", f"{D}/{UUID0}"),
        ("GET", "/ad/v1/doctor"),
        ("POST", "/ad/v1/mcp/"),
        ("POST", "/ad/v1/no-such-route"),
    ],
)
def test_a_2_mib_body_is_refused_before_parsing(client, method, path):
    headers = {"Content-Type": "application/json", "Authorization": "Bearer sk_am_x"}
    declared = client.request(method, path, content=TWO_MIB, headers=headers)
    error = envelope(declared, "PAYLOAD_TOO_LARGE", 413)
    assert error["details"] == {"limit_bytes": MAX_BODY_BYTES}


def test_a_streamed_body_without_a_length_is_cut_at_1_mib(client):
    def chunks():
        for _ in range(3):
            yield b"x" * MAX_BODY_BYTES

    response = client.post(D, content=chunks(), headers={"Content-Type": "application/json"})
    envelope(response, "PAYLOAD_TOO_LARGE", 413)


def test_limit_is_1_to_200_and_no_cors_header_is_sent(client):
    for limit in ("0", "201"):
        response = client.get(f"{D}?limit={limit}", headers={"Origin": "https://evil.example"})
        envelope(response, "VALIDATION_ERROR", 400)
        assert "access-control-allow-origin" not in response.headers


def test_every_route_under_ad_v1_is_a_capability_or_transport():
    routes = {
        (method, route.path)
        for route in create_app().routes
        if route.path.startswith("/ad/v1") and route.path not in TRANSPORT
        for method in getattr(route, "methods", ()) or ()
    }
    assert routes == {cap.http for cap in CAPS if cap.http} | {("GET", p) for p in STREAMS}
    assert set(STREAMS.values()) == {"events.list"}  # the one stream form (design 20 section 4.1)


def test_the_mcp_url_without_a_slash_is_served_not_redirected(client):
    response = client.post("/ad/v1/mcp", json={}, follow_redirects=False)
    envelope(response, "UNAUTHORIZED", 401)  # a 307 would drop the bearer on a scheme change


def test_concurrent_ready_calls_share_one_database_connection(monkeypatch):
    real, lock, state = http.store_checks, threading.Lock(), {"now": 0, "most": 0, "calls": 0}

    def counted():
        with lock:
            state["now"] += 1
            state["calls"] += 1
            state["most"] = max(state["most"], state["now"])
        time.sleep(0.05)
        try:
            return real()
        finally:
            with lock:
                state["now"] -= 1

    monkeypatch.setattr(http, "store_checks", counted)
    monkeypatch.delenv("AD_DSN", raising=False)
    with TestClient(create_app(Platform(f"http://127.0.0.1:{closed_port()}"))) as c:
        with ThreadPoolExecutor(20) as pool:
            codes = list(pool.map(lambda _: c.get("/ready").status_code, range(20)))
    assert codes == [503] * 20
    assert state["most"] == 1 and state["calls"] < 20


def test_x_forwarded_for_counts_only_from_a_trusted_proxy(monkeypatch):
    async def echo(scope, receive, send):
        await JSONResponse(scope["client"][0])(scope, receive, send)

    xff = {"X-Forwarded-For": "203.0.113.9"}

    def seen(peer: str) -> str:
        return TestClient(proxied(echo), client=(peer, 1)).get("/", headers=xff).json()

    monkeypatch.setenv("AD_TRUSTED_PROXIES", "10.0.0.0/8, 192.0.2.1")
    assert seen("10.0.0.5") == seen("192.0.2.1") == "203.0.113.9"
    assert seen("198.51.100.7") == "198.51.100.7"  # not listed: its own address, header ignored
    monkeypatch.setenv("AD_TRUSTED_PROXIES", "")
    assert seen("10.0.0.5") == "10.0.0.5"  # empty: loopback only
    assert seen("127.0.0.1") == "203.0.113.9"
