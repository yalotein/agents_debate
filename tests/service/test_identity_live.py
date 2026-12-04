"""Identity on AD's own faces against the real agents_memory platform (gate tier 2; row 4.4).

Over HTTP: the web sign-in sets the cookie and returns no token; a key mint from the cookie
needs the password every time and a key never mints a key; teams, members and invites pass
through, and a removed member's next debate request fails with no restart; AM's own errors
keep their code. Through the CLI: sign in with the password on stdin, the saved session is
used by later commands, and the CLI and HTTP answers are the same.
"""

import json
import os
import subprocess
import sys
from http.cookies import SimpleCookie

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from agents_debate.web_session import COOKIE
from tests.service.support import PASSWORD, person, serving
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
WEB = {"X-AD-Client": "web"}


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as client:
        yield client


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def code_of(response) -> str:
    return response.json()["error"]["code"]


def test_web_sign_in_cookie_key_mint_and_sign_out(api):
    a = person()
    signed = api.post("/ad/v1/auth/session", json={"email": a.email, "password": PASSWORD},
                      headers=WEB)  # fmt: skip
    assert signed.status_code == 200, signed.text
    assert set(signed.json()) == {"user_id", "email", "expires_at"}
    session = SimpleCookie(signed.headers["set-cookie"])[COOKIE].value
    assert session.startswith("ams_")
    cookie = {"Cookie": f"{COOKIE}={session}"}
    me = api.get("/ad/v1/me", headers=cookie).json()
    assert (me["user_id"], me["email"], me["key_kind"]) == (a.user_id, a.email, None)

    mint = {"label": "laptop", "password": PASSWORD}
    no_header = api.post("/ad/v1/keys", json=mint, headers=cookie)
    assert (no_header.status_code, code_of(no_header)) == (401, "UNAUTHORIZED")
    wrong = api.post("/ad/v1/keys", json={**mint, "password": "wrong"}, headers={**cookie, **WEB})
    assert (wrong.status_code, code_of(wrong)) == (401, "INVALID_CREDENTIALS")
    made = api.post("/ad/v1/keys", json=mint, headers={**cookie, **WEB})
    assert made.status_code == 201, made.text
    key = made.json()
    assert key["api_key"].startswith("sk_am_") and key["label"] == "laptop"
    # A key never mints a key, whatever password it brings (ruling F13).
    again = api.post("/ad/v1/keys", json=mint, headers=bearer(key["api_key"]))
    assert (again.status_code, code_of(again)) == (403, "SESSION_REQUIRED")
    listed = api.get("/ad/v1/keys?limit=5", headers=cookie).json()
    assert [k["key_id"] for k in listed["keys"]] == [key["key_id"]]
    gone = api.delete(f"/ad/v1/keys/{key['key_id']}", headers={**cookie, **WEB})
    assert gone.status_code == 204
    assert api.get("/ad/v1/keys", headers=cookie).json()["keys"] == []

    out = api.delete("/ad/v1/auth/session", headers={**cookie, **WEB})
    assert out.status_code == 204
    assert SimpleCookie(out.headers["set-cookie"])[COOKIE].value == ""
    assert code_of(api.get("/ad/v1/me", headers=cookie)) == "UNAUTHORIZED"


def test_teams_members_and_invites_pass_through(api):
    a, b, c = person(), person(), person()
    made = api.post("/ad/v1/workspaces", json={"name": "Team T"}, headers=bearer(a.token))
    assert made.status_code == 201, made.text
    team = made.json()["team_id"]
    listed = api.get("/ad/v1/workspaces", headers=bearer(a.token)).json()
    assert team in {w["workspace_id"] for w in listed["workspaces"]}

    members = f"/ad/v1/w/{team}/members"
    asked = api.post(members, json={"user": b.email}, headers=bearer(a.token))
    assert asked.status_code == 201, asked.text  # an existing account is invited (MSEC-08)
    invite = asked.json()["invite_id"]
    pending = api.get(f"/ad/v1/w/{team}/invites", headers=bearer(a.token)).json()
    assert invite in str(pending)
    accepted = api.post(f"/ad/v1/invites/{invite}/accept", headers=bearer(b.token))
    assert accepted.status_code == 200 and accepted.json()["team_id"] == team
    roster = api.get(members, headers=bearer(b.token)).json()["members"]
    assert {m["user_id"] for m in roster} == {a.user_id, b.user_id}
    debates = f"/ad/v1/w/{team}/debates"
    assert api.get(debates, headers=bearer(b.token)).status_code == 200

    # Only an owner removes; AM's code passes on. Then B's next request fails, no restart.
    refused = api.delete(f"{members}/{a.user_id}", headers=bearer(b.token))
    assert (refused.status_code, code_of(refused)) == (403, "OWNER_REQUIRED")
    assert api.delete(f"{members}/{b.user_id}", headers=bearer(a.token)).status_code == 204
    after = api.get(debates, headers=bearer(b.token))
    assert (after.status_code, code_of(after)) == (404, "WORKSPACE_NOT_AVAILABLE")

    offered = api.post(f"/ad/v1/w/{team}/invites", json={"user": c.user_id},
                       headers=bearer(a.token))  # fmt: skip
    assert offered.status_code == 201, offered.text
    revoke = f"/ad/v1/w/{team}/invites/{offered.json()['invite_id']}"
    assert api.delete(revoke, headers=bearer(a.token)).status_code == 204
    late = api.post(f"/ad/v1/invites/{offered.json()['invite_id']}/accept",
                    headers=bearer(c.token))  # fmt: skip
    assert late.status_code == 404


def test_the_mailed_link_routes_pass_am_errors_on(api):
    reset = api.post("/ad/v1/auth/password-reset", json={"email": "x@example.test"})
    assert (reset.status_code, code_of(reset)) == (503, "MAIL_NOT_CONFIGURED")
    bad = api.post("/ad/v1/auth/password", json={"token": "nope", "password": PASSWORD})
    assert (bad.status_code, code_of(bad)) == (400, "TOKEN_INVALID")
    zh = api.post("/ad/v1/auth/magic-link/redeem", json={"token": "nope"},
                  headers={"X-AD-Lang": "zh"})  # fmt: skip
    assert zh.json()["error"]["message"] == zh.json()["error"]["message_zh"]


def cli(url: str, home, *words: str, stdin: str = "") -> tuple[int, str, str]:
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "AGENTS_DEBATE_URL": url}
    done = subprocess.run(
        [sys.executable, "-m", "agents_debate", *words],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
        input=stdin,
    )
    return done.returncode, done.stdout, done.stderr


def test_the_cli_signs_in_once_and_answers_like_http(api, tmp_path):
    a = person()
    with serving() as url:
        code, out, err = cli(url, tmp_path, "--json", "auth", "login", "--email", a.email,
                             stdin=PASSWORD + "\n")  # fmt: skip
        assert code == 0, err
        assert set(json.loads(out)) == {"user_id", "email", "expires_at"}  # no token printed
        saved = json.loads((tmp_path / ".config/agents_debate/credentials.json").read_text())
        me = api.get("/ad/v1/me", headers=bearer(saved["access_token"])).json()
        assert json.loads(cli(url, tmp_path, "--json", "auth", "whoami")[1]) == me
        code, out, _ = cli(url, tmp_path, "--json", "workspaces", "create", "Team T")
        team = json.loads(out)["team_id"]
        _, out, _ = cli(url, tmp_path, "--json", "workspaces", "list")
        same = api.get("/ad/v1/workspaces", headers=bearer(saved["access_token"])).json()
        assert json.loads(out) == same and team in out
        _, out, _ = cli(url, tmp_path, "--json", "--workspace", team, "members", "list")
        assert [m["user_id"] for m in json.loads(out)["members"]] == [a.user_id]

        # The password is asked on every mint; none on stdin is a validation error.
        code, out, _ = cli(url, tmp_path, "--json", "keys", "create", "--label", "ci")
        assert code == 3 and json.loads(out)["error"]["details"]["fields"][0]["field"] == "password"
        code, out, err = cli(url, tmp_path, "keys", "create", "--label", "ci", "--pin", team,
                             stdin=PASSWORD + "\n")  # fmt: skip
        assert code == 0 and "sk_am_" in out and err.strip(), err
        key_id = next(line.split(": ", 1)[1] for line in out.splitlines() if "key_id" in line)
        assert cli(url, tmp_path, "keys", "revoke", key_id, "--yes")[0] == 0

        assert cli(url, tmp_path, "auth", "logout")[0] == 0
        assert not (tmp_path / ".config/agents_debate/credentials.json").exists()
        assert cli(url, tmp_path, "auth", "whoami")[0] == 5
