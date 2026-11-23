"""Identity rules that need no service (design 12 TB1 and TB2, design 20 sections 3.2 and 4.2).

Which credential a request carries, the cookie flags, the pass-through allow list, the path
values sent to agents_memory, the pinned-key rule, and an unreachable platform.
"""

import socket
from http.cookies import SimpleCookie

import pytest
from starlette.requests import Request
from starlette.responses import Response

from agents_debate.errors import ApiError
from agents_debate.identity import Platform, Principal, workspace_of
from agents_debate.web_session import (
    COOKIE,
    PASS_THROUGH,
    credential,
    forward,
    session_answer,
    sign_out,
)


def request(method="GET", headers=None, cookie=None) -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    if cookie:
        raw.append((b"cookie", f"{COOKIE}={cookie}".encode()))
    return Request({"type": "http", "method": method, "path": "/ad/v1/x", "headers": raw})


def closed_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def code_of(call) -> str:
    with pytest.raises(ApiError) as caught:
        call()
    return caught.value.code


def test_bearer_wins_and_a_cookie_read_needs_no_header():
    assert credential(request(headers={"Authorization": "Bearer sk_am_x"}, cookie="ams_y")) == (
        "sk_am_x"
    )
    assert credential(request(cookie="ams_y")) == "ams_y"


def test_a_cookie_write_without_the_web_header_is_refused():
    # Design 12 TB1: a cross-site form cannot send X-AD-Client, so it cannot write.
    with pytest.raises(ApiError) as caught:
        credential(request("POST", cookie="ams_y"))
    assert (caught.value.code, caught.value.details) == (
        "UNAUTHORIZED",
        {"reason": "client_header_required"},
    )
    assert credential(request("POST", {"X-AD-Client": "web"}, cookie="ams_y")) == "ams_y"


@pytest.mark.parametrize("header", [None, "Basic abc", "Bearer ", "ams_x"])
def test_no_usable_credential_is_unauthorized(header):
    headers = {"Authorization": header} if header else {}
    assert code_of(lambda: credential(request(headers=headers))) == "UNAUTHORIZED"


def test_web_sign_in_sets_the_cookie_and_returns_no_token():
    body = {
        "access_token": "ams_secret",
        "token_type": "bearer",
        "expires_at": "2999-01-01T00:00:00+00:00",
        "user_id": "u1",
        "email": "a@example.test",
    }
    response = Response()
    out = session_answer(body, web=True, response=response)
    assert out == {"user_id": "u1", "email": "a@example.test", "expires_at": body["expires_at"]}
    header = response.headers["set-cookie"]
    morsel = SimpleCookie(header)[COOKIE]
    assert morsel.value == "ams_secret"
    assert morsel["path"] == "/ad" and morsel["samesite"].lower() == "strict"
    assert morsel["httponly"] and morsel["secure"] and int(morsel["max-age"]) > 0
    # Without the web header the caller gets AM's session shape and no cookie.
    response = Response()
    assert session_answer(body, web=False, response=response) == body
    assert "set-cookie" not in response.headers


def test_the_allow_list_is_the_identity_rows():
    assert sorted(PASS_THROUGH) == sorted(
        [
            "auth.login",
            "auth.logout",
            "auth.whoami",
            "auth.reset_request",
            "auth.magic_request",
            "auth.password_set",
            "auth.reset_confirm",
            "auth.magic_redeem",
            "workspaces.list",
            "workspaces.create",
            "members.list",
            "members.add",
            "members.remove",
            "invites.create",
            "invites.list",
            "invites.mine",
            "invites.revoke",
            "invites.accept",
            "keys.list",
            "keys.create",
            "keys.revoke",
        ]
    )
    assert PASS_THROUGH["invites.mine"].method == "GET"
    assert PASS_THROUGH["invites.mine"].path == "/invites"
    with pytest.raises(KeyError):
        forward(Platform("http://127.0.0.1:9"), "teams.delete", bearer="ams_x")


@pytest.mark.parametrize("value", ["..", "a/../keys", "x?y=1", "x#y", "", "a b", "%2e%2e"])
def test_path_values_cannot_reach_another_am_route(value):
    platform = Platform(f"http://127.0.0.1:{closed_port()}")
    call = lambda: forward(  # noqa: E731
        platform, "members.remove", bearer="ams_x", path={"ws": "team_1", "user_id": value}
    )
    assert code_of(call) == "VALIDATION_ERROR"


def test_a_signed_in_row_needs_a_credential_and_a_seat_token_never_reaches_am():
    platform = Platform(f"http://127.0.0.1:{closed_port()}")
    assert code_of(lambda: forward(platform, "keys.list")) == "UNAUTHORIZED"
    assert code_of(lambda: platform.principal("sk_ad_seat_abc")) == "UNAUTHORIZED"


def test_an_unreachable_platform_is_identity_unavailable_and_not_cached():
    port = closed_port()
    platform = Platform(f"http://127.0.0.1:{port}")
    assert code_of(lambda: platform.principal("ams_x")) == "IDENTITY_UNAVAILABLE"
    assert platform._cache == {}
    # Sign-out still clears the browser cookie when the platform cannot be reached.
    response = Response()
    assert code_of(lambda: sign_out(platform, "ams_x", response)) == "IDENTITY_UNAVAILABLE"
    assert f'{COOKIE}=""' in response.headers["set-cookie"]


TEAM_A, TEAM_B = "team_" + "a" * 32, "team_" + "b" * 32


def test_a_pinned_key_names_only_its_own_workspace():
    person = Principal("u1", None, "session", None, None, None)
    pinned = Principal("u1", None, "key", "pinned", TEAM_A, None)
    assert workspace_of(person, "me") == "u1"
    assert workspace_of(person, TEAM_B) == TEAM_B  # membership is the database gate's job
    assert workspace_of(pinned, TEAM_A) == TEAM_A
    for ws in ("me", "u1", TEAM_B):
        assert code_of(lambda: workspace_of(pinned, ws)) == "WORKSPACE_NOT_AVAILABLE"


def test_a_workspace_id_agents_memory_never_makes_is_refused_before_the_gate():
    person = Principal("u1", None, "session", None, None, None)
    assert workspace_of(person, "0f8e5c1a-7d2b-4c3e-9a1f-2b3c4d5e6f70") != ""  # a uuid4 user
    for ws in ("team_b", "team_" + "B" * 32, "team_" + "a" * 33, "x" * 129, "-u", "a b", ""):
        assert code_of(lambda: workspace_of(person, ws)) == "WORKSPACE_NOT_AVAILABLE", ws


def test_the_platform_url_must_be_http():
    with pytest.raises(ValueError):
        Platform("file:///etc/passwd")
