"""Bearer to principal and the pass-through, on the real agents_memory platform (gate tier 2).

Design 10 section 2 steps 2 and 3, design 12 TB2 and section 2: ``GET /am/v1/me`` answers are
cached 30 s by token hash and refusals 5 s; sign-out takes effect at once; AM's errors keep
their code and status; a pinned key names only its own workspace; a key cannot mint a key.
"""

import pytest
import requests
from starlette.responses import Response

from agents_debate.errors import AmError, ApiError
from agents_debate.identity import Platform, workspace_of
from agents_debate.web_session import forward, sign_out
from tests.service.support import PASSWORD, new_team, person
from tests.tier2 import PLATFORM_URL, requires_tier2

pytestmark = requires_tier2


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def counted(clock: Clock) -> tuple[Platform, list[str]]:
    """A platform client that records each request it really sends to AM."""
    platform, sent = Platform(clock=clock), []
    platform.http.hooks["response"].append(lambda r, *a, **k: sent.append(r.request.path_url))
    return platform, sent


def refused(call) -> AmError:
    with pytest.raises(AmError) as caught:
        call()
    return caught.value


def test_a_session_resolves_and_is_cached_30_seconds():
    a, clock = person(), Clock()
    platform, sent = counted(clock)
    principal = platform.principal(a.token)
    assert (principal.user_id, principal.email, principal.key_kind) == (a.user_id, a.email, None)
    clock.now += 29
    assert platform.principal(a.token) == principal
    assert sent == ["/am/v1/me"]

    # Signed out elsewhere: this cache still answers until its 30 s end, then AM refuses.
    forward(Platform(), "auth.logout", bearer=a.token)
    assert platform.principal(a.token).user_id == a.user_id
    clock.now += 2
    error = refused(lambda: platform.principal(a.token))
    assert (error.code, error.status) == ("UNAUTHORIZED", 401)
    assert len(sent) == 2
    # The refusal is cached 5 s, then asked again.
    clock.now += 4
    assert refused(lambda: platform.principal(a.token)).code == "UNAUTHORIZED"
    assert len(sent) == 2
    clock.now += 2
    refused(lambda: platform.principal(a.token))
    assert len(sent) == 3


def test_sign_out_through_ad_takes_effect_at_once():
    a = person()
    platform = Platform()
    platform.principal(a.token)
    response = Response()
    sign_out(platform, a.token, response)
    assert 'ad_session=""' in response.headers["set-cookie"]
    assert refused(lambda: platform.principal(a.token)).code == "UNAUTHORIZED"


def test_am_errors_pass_through_with_their_code_status_and_texts():
    a, b = person(), person()
    team = new_team(a)
    platform = Platform()
    cases = [
        # (capability, bearer, path, body, AM method, AM path)
        ("members.list", b.token, {"ws": team}, None, "GET", f"/teams/{team}/members"),
        ("keys.create", a.token, None, {"label": "x", "password": "wrong"}, "POST", "/keys"),
        ("keys.create", a.token, None, {"label": "x"}, "POST", "/keys"),
    ]
    for cap, bearer, path, body, method, am_path in cases:
        error = refused(lambda: forward(platform, cap, bearer=bearer, path=path, body=body))
        raw = requests.request(
            method,
            f"{PLATFORM_URL}/am/v1{am_path}",
            headers={"Authorization": f"Bearer {bearer}"},
            json=body,
            timeout=15,
        )
        assert error.status == raw.status_code >= 400, cap
        assert error.code == raw.json()["error"]["code"], cap
        assert set(error.body["error"]) >= {"code", "message", "message_zh", "details"}
    # Chinese reader: AM's own text comes back in Chinese.
    zh = refused(
        lambda: forward(platform, "members.list", bearer=b.token, path={"ws": team}, lang="zh")
    )
    assert zh.body["error"]["message"] == zh.body["error"]["message_zh"]


def test_a_pinned_key_names_only_its_team_and_cannot_mint_a_key():
    a = person()
    team = new_team(a)
    platform = Platform()
    _, minted = forward(
        platform,
        "keys.create",
        bearer=a.token,
        body={"label": "pinned", "workspace_id": team, "password": PASSWORD},
    )
    key = minted["api_key"]
    principal = platform.principal(key)
    assert (principal.user_id, principal.key_kind, principal.pinned_workspace_id) == (
        a.user_id,
        "pinned",
        team,
    )
    assert workspace_of(principal, team) == team
    with pytest.raises(ApiError) as caught:
        workspace_of(principal, "me")
    assert caught.value.code == "WORKSPACE_NOT_AVAILABLE"
    # A key cannot mint keys, whatever password it brings: a pinned key is refused on a
    # personal route, a personal key gets SESSION_REQUIRED (ruling F13).
    _, personal = forward(
        platform, "keys.create", bearer=a.token, body={"label": "p", "password": PASSWORD}
    )
    mint = {"label": "x", "password": PASSWORD}
    for bearer, code in (
        (key, "PINNED_KEY_NOT_ALLOWED"),
        (personal["api_key"], "SESSION_REQUIRED"),
    ):
        error = refused(lambda: forward(platform, "keys.create", bearer=bearer, body=mint))
        assert error.code == code


def test_workspaces_and_keys_list_through_the_pass_through():
    a = person()
    team = new_team(a)
    platform = Platform()
    _, listed = forward(platform, "workspaces.list", bearer=a.token, body={})
    assert team in str(listed)
    status, keys = forward(platform, "keys.list", bearer=a.token, query={"limit": 5})
    assert status == 200 and keys["keys"] == []
