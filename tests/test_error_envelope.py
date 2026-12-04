"""Every error reply carries AM's envelope in the reader language (design 40 test 7).

No services: these errors happen before agents_memory or Postgres is asked, or because the
platform address answers nothing. The same envelope comes back from the MCP endpoint.
"""

import socket

import pytest
from fastapi.testclient import TestClient

from agents_debate.errors import CODES, error_body
from agents_debate.faces.http import create_app
from agents_debate.i18n import accept_language, catalogue
from agents_debate.identity import Platform

D = "/ad/v1/w/me/debates"
UUID0 = "00000000-0000-0000-0000-000000000000"


def closed_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def client():
    app = create_app(Platform(f"http://127.0.0.1:{closed_port()}"))
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def envelope(response, code: str, status: int) -> dict:
    assert response.status_code == status, response.text
    error = response.json()["error"]
    assert set(error) == {"code", "message", "message_zh", "request_id", "details"}
    assert error["code"] == code
    assert error["request_id"].startswith("req_")
    assert error["message"] and error["message_zh"]
    return error


@pytest.mark.parametrize(
    ("method", "path", "code", "status"),
    [
        ("GET", D, "UNAUTHORIZED", 401),
        ("GET", f"{D}/{UUID0}", "UNAUTHORIZED", 401),
        ("GET", "/ad/v1/doctor", "UNAUTHORIZED", 401),
        ("GET", f"{D}?limit=201", "VALIDATION_ERROR", 400),
        ("GET", f"{D}/not-a-uuid", "VALIDATION_ERROR", 400),
        ("GET", "/ad/v1/nothing-here", "NOT_FOUND", 404),
    ],
)
def test_errors_are_the_envelope_and_zh_makes_both_texts_equal(client, method, path, code, status):
    en = envelope(client.request(method, path), code, status)
    assert en["message"] != en["message_zh"]
    zh = envelope(client.request(method, path, headers={"X-AD-Lang": "zh"}), code, status)
    assert zh["message"] == zh["message_zh"] == en["message_zh"]
    # The header beats Accept-Language; Accept-Language alone also works.
    pinned = client.request(method, path, headers={"X-AD-Lang": "en", "Accept-Language": "zh"})
    assert envelope(pinned, code, status)["message"] == en["message"]
    browser = client.request(method, path, headers={"Accept-Language": "fr, zh-CN;q=0.8"})
    assert envelope(browser, code, status)["message"] == zh["message"]


def test_a_validation_error_names_fields_and_reasons(client):
    error = envelope(client.get(f"{D}?limit=201&status=done"), "VALIDATION_ERROR", 400)
    assert sorted(map(tuple, (f.values() for f in error["details"]["fields"]))) == [
        ("limit", "too_large"),
        ("status", "not_allowed"),
    ]
    body = client.post(D, content=b"{not json", headers={"Content-Type": "application/json"})
    assert envelope(body, "VALIDATION_ERROR", 400)["details"]["fields"][0]["field"] == "body"


def test_identity_down_is_identity_unavailable(client):
    response = client.get(D, headers={"Authorization": "Bearer sk_am_unreachable"})
    envelope(response, "IDENTITY_UNAVAILABLE", 503)
    # A seat token never leaves AD: it is refused here, not sent to agents_memory.
    seat = client.get(D, headers={"Authorization": "Bearer sk_ad_seat_x"})
    envelope(seat, "UNAUTHORIZED", 401)


def test_the_mcp_endpoint_needs_a_known_caller_and_answers_with_the_envelope(client):
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    headers = {"Accept": "application/json, text/event-stream", "X-AD-Lang": "zh"}
    error = envelope(client.post("/ad/v1/mcp/", json=call, headers=headers), "UNAUTHORIZED", 401)
    assert error["message"] == error["message_zh"]
    with_cookie = {**headers, "Cookie": "ad_session=ams_x"}  # a cookie is never read here
    envelope(client.post("/ad/v1/mcp/", json=call, headers=with_cookie), "UNAUTHORIZED", 401)
    unknown = {**headers, "Authorization": "Bearer sk_am_unreachable"}
    envelope(client.post("/ad/v1/mcp/", json=call, headers=unknown), "IDENTITY_UNAVAILABLE", 503)
    made_up = {**headers, "Authorization": "Bearer sk_ad_seat_made_up"}  # no such seat token
    envelope(client.post("/ad/v1/mcp/", json=call, headers=made_up), "UNAUTHORIZED", 401)


def test_every_code_has_both_texts_and_the_unknown_code_is_internal():
    for code in CODES:
        for part in ("message", "hint"):
            assert (
                catalogue("en")[f"error.{code}.{part}"] != catalogue("zh")[f"error.{code}.{part}"]
            )
    assert error_body("NO_SUCH_CODE", "en")["error"]["code"] == "INTERNAL_ERROR"


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("zh-CN,zh;q=0.9,en;q=0.8", "zh"),
        ("en-US,en;q=0.9,zh;q=0.8", "en"),
        ("fr-FR, en;q=0.5, zh;q=0.7", "zh"),
        ("zh-TW", "zh"),
        ("zh;q=0, en;q=0.1", "en"),
        ("fr, de", None),
        ("", None),
    ],
)
def test_accept_language_takes_the_highest_weight_first(header, expected):
    assert accept_language(header) == expected
