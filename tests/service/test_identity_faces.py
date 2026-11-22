"""Identity on AD's own faces, with no services (plan row 4.4; design 20 sections 3.2 and 5).

The 20 pass-throughs are HTTP and CLI capabilities with a recorded reason for every missing
face; none is an MCP tool. A password is never a flag and is asked on every key mint. Here the
platform address answers nothing, so a 503 proves a call was let through to agents_memory and
any other answer proves AD stopped it first.
"""

import io
import json
import os
import stat
import subprocess
import sys
from http.cookies import SimpleCookie

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces import cli
from agents_debate.faces.http import create_app
from agents_debate.faces.mcp import tool_caps
from agents_debate.identity import Platform
from agents_debate.service.registry import BY_ID, CAPS
from agents_debate.web_session import COOKIE, PASS_THROUGH
from tests.test_error_envelope import closed_port, envelope

MAILED = {"auth.reset_request", "auth.magic_request", "auth.password_set", "auth.reset_confirm",
          "auth.magic_redeem"}  # fmt: skip
SECRET = {"auth.login", "keys.list", "keys.create", "keys.revoke"}


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(Platform(f"http://127.0.0.1:{closed_port()}"))) as c:
        yield c


def test_every_identity_row_is_off_mcp_with_its_reason():
    identity = [cap for cap in CAPS if cap.id in PASS_THROUGH]
    assert len(identity) == 20 and not set(tool_caps()) & {c.mcp for c in identity}
    for cap in identity:
        assert cap.mcp is None and cap.http is not None, cap.id
        want = "secret_in_or_out" if cap.id in SECRET else "administration"
        if cap.id in MAILED:
            assert cap.cli is None and dict(cap.face_reason) == {
                "mcp": "browser_transport",
                "cli": "browser_transport",
            }
        else:
            assert cap.cli and dict(cap.face_reason) == {"mcp": want}, cap.id
        assert "web" in cap.faces


def test_a_key_mint_needs_the_password_and_never_a_seat_token(client):
    seat = {"Authorization": "Bearer sk_ad_seat_x"}
    missing = client.post("/ad/v1/keys", json={"label": "x"})
    error = envelope(missing, "VALIDATION_ERROR", 400)
    assert error["details"]["fields"] == [{"field": "password", "reason": "required"}]
    # A seat token is refused by AD itself, before the body is read (row 5.5's SeatGate): it
    # never reaches agents_memory (that would be 503).
    envelope(client.post("/ad/v1/keys", json={"label": "x"}, headers=seat), "UNAUTHORIZED", 401)
    refused = client.post("/ad/v1/keys", json={"label": "x", "password": "p"}, headers=seat)
    envelope(refused, "UNAUTHORIZED", 401)
    envelope(client.get("/ad/v1/keys", headers=seat), "UNAUTHORIZED", 401)


def test_sign_in_and_the_mailed_links_need_no_credential(client):
    for path, body in (
        ("/ad/v1/auth/session", {"email": "a@example.test", "password": "p"}),
        ("/ad/v1/auth/password-reset", {"email": "a@example.test"}),
        ("/ad/v1/auth/magic-link/redeem", {"token": "t"}),
    ):
        envelope(client.post(path, json=body), "IDENTITY_UNAVAILABLE", 503)
    envelope(client.get("/ad/v1/me"), "UNAUTHORIZED", 401)
    envelope(client.post("/ad/v1/workspaces", json={"name": "T"}), "UNAUTHORIZED", 401)


def test_signing_out_clears_the_cookie_even_when_the_platform_is_down(client):
    headers = {"Cookie": f"{COOKIE}=ams_x", "X-AD-Client": "web"}
    response = client.delete("/ad/v1/auth/session", headers=headers)
    envelope(response, "IDENTITY_UNAVAILABLE", 503)
    assert SimpleCookie(response.headers["set-cookie"])[COOKIE].value == ""


def test_the_cli_never_takes_a_password_flag_and_reads_it_every_time(monkeypatch):
    parser = cli.build_parser()
    for words in (["auth", "login", "--password", "p"], ["keys", "create", "--password", "p"]):
        with pytest.raises(SystemExit) as stopped:
            parser.parse_args(words)
        assert stopped.value.code == 2
    monkeypatch.setattr(sys, "stdin", io.StringIO("first\nsecond\n"))
    ns = parser.parse_args(["keys", "create", "--label", "ci", "--pin", "team_1"])
    cap = BY_ID["keys.create"]
    assert cli.request_fields(cap, ns, parser) == {
        "label": "ci",
        "pin": "team_1",
        "password": "first",
    }
    assert cli.request_fields(cap, ns, parser)["password"] == "second"
    assert "password" not in cli.request_fields(cap, ns, parser)  # stdin is empty now


def test_the_saved_session_is_private_and_bound_to_its_address(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cli._save("http://a.test", {"access_token": "ams_1", "user_id": "u", "email": "e"})
    path = cli.credentials_path()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert json.loads(path.read_text())["access_token"] == "ams_1"
    assert cli._saved("http://a.test") == "ams_1" and cli._saved("http://b.test") is None
    path.chmod(0o644)
    cli._save("http://a.test", {"access_token": "ams_2"})
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_sign_out_forgets_the_saved_session_when_the_api_is_down(tmp_path):
    path = tmp_path / ".config" / "agents_debate" / "credentials.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"url": "x", "access_token": "ams_1"}')
    url = f"http://127.0.0.1:{closed_port()}"
    env = {**os.environ, "HOME": str(tmp_path), "AGENTS_DEBATE_URL": url}
    env.pop("AGENTS_MEMORY_API_KEY", None)
    done = subprocess.run(
        [sys.executable, "-m", "agents_debate", "auth", "logout"],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
        stdin=subprocess.DEVNULL,
    )
    assert done.returncode == 4, done.stderr
    assert not path.exists()
