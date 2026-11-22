"""A2A seats on real services (rescue row 9.1; design 11 section 9.2, design 12 TB7, B23).

The API runs in process, a real runner process runs the debate with the fake debater CLI of
``tests/runner/support.py`` for its ``claude_code`` seat and the judge, the test plays the
``connected`` seat itself (E16), and the ``a2a`` seat is a real A2A 1.0 server built with the
official SDK on loopback (``AD_A2A_ALLOW_LOOPBACK=1``). Registration is owner-only and stores the
credential sealed (the API's role cannot select the column; it gets one agent's sealed value of
its own workspace through the probe's definer only, for the registrant or a workspace owner,
ruling F45); a new agent counts only after one probe turn; a changed card is refused at start
until an owner accepts it; a card on a private address is refused; a send that failed once is sent again with the same message id and the turn still
makes one speech. Gate tier 2 only.
"""

import signal
import time
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from tests.a2a.sdk_server import REPLY, TOKEN, Server
from tests.integration.test_connected_seats import agent_with_token, answer, auth, code_of, take
from tests.runner.support import events, fake_cli, one, start_runner, status
from tests.service.support import join, new_team, person
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


@pytest.fixture(scope="module")
def room():
    a, b = person(), person()  # a owns the team, b is a member
    team = new_team(a)
    join(a, team, b)
    with TestClient(create_app()) as api:
        yield api, a, b, team


@pytest.fixture
def remote(monkeypatch):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    with Server() as server:
        yield server


def register(api, who, team: str, name: str, card_url: str, credential: str | None = TOKEN):
    body = {"name": name, "kind": "a2a", "card_url": card_url}
    if credential:
        body["credential"] = credential
    return api.post(f"/ad/v1/w/{team}/agents", json=body, headers=auth(who.token))


def check(api, who, team: str, name: str, **fields):
    return api.post(f"/ad/v1/w/{team}/agents/{name}/check", json=fields, headers=auth(who.token))


def test_registration_is_owner_only_and_the_credential_is_sealed(room, remote):
    api, a, b, team = room
    name = f"remote-{uuid.uuid4().hex[:6]}"
    refused = register(api, b, team, name, remote.url)
    assert (refused.status_code, code_of(refused)) == (403, "OWNER_REQUIRED")
    made = register(api, a, team, name, remote.url)
    assert made.status_code == 201, made.text
    agent = made.json()
    assert TOKEN not in made.text and "credential" not in agent
    assert (agent["kind"], agent["status"]) == ("a2a", "unverified")
    assert agent["interface_url"] == remote.url and len(agent["card_sha256"]) == 64
    sealed = one("SELECT credential_enc FROM agents_debate.agents WHERE id = %s", agent["id"])[0]
    assert sealed and TOKEN.encode() not in bytes(sealed)
    acts = one(
        "SELECT array_agg(action ORDER BY created_at), bool_or(detail::text LIKE %s)"
        " FROM agents_debate.audit_log WHERE target = %s",
        f"%{TOKEN}%",
        agent["id"],
    )
    assert acts == (["agent.registered", "agent.credential_stored"], False)
    with connect("AD_DSN") as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("SELECT credential_enc FROM agents_debate.agents")  # the API's own role
    probe = "SELECT agents_debate.ad_agent_credential(%s)"  # agents.check's definer (W9-02)
    with connect("AD_DSN") as conn:  # outside a workspace context: nothing
        assert conn.execute(probe, (agent["id"],)).fetchone()[0] is None
    with connect("AD_DSN") as conn:  # in it, the registrant: the sealed value, the API opens it
        conn.execute("SELECT agents_debate.ad_set_context(%s, %s)", (team, a.user_id))
        assert bytes(conn.execute(probe, (agent["id"],)).fetchone()[0]) == bytes(sealed)
    with connect("AD_DSN") as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("SELECT agents_debate.ad_set_context(%s, %s)", (team, b.user_id))
        conn.execute(probe, (agent["id"],))  # a member who is neither: refused (ruling F45)
    minted = api.post(f"/ad/v1/w/{team}/agents/{name}/tokens", headers=auth(a.token))
    assert (minted.status_code, code_of(minted)) == (404, "NOT_FOUND")  # it pulls nothing


def test_a_card_on_a_private_address_is_refused(room, monkeypatch):
    api, a, _b, team = room
    monkeypatch.delenv("AD_A2A_ALLOW_LOOPBACK", raising=False)
    refused = register(api, a, team, f"private-{uuid.uuid4().hex[:6]}", "https://localhost/")
    assert (refused.status_code, code_of(refused)) == (502, "AGENT_UNREACHABLE")
    assert refused.json()["error"]["details"] == {"reason": "address_not_allowed"}


def test_a_changed_card_is_refused_until_an_owner_accepts_it(room, remote):
    api, a, b, team = room
    name = f"remote-{uuid.uuid4().hex[:6]}"
    assert register(api, a, team, name, remote.url).status_code == 201
    body = {"topic": "Should cards be pinned?", "config": {"rounds": 3, "web_search": False},
            "seats": [{"name": "Cy", "stance": "support", "kind": "claude_code"},
                      {"name": "Rex", "stance": "oppose", "kind": "a2a", "agent": name}]}  # fmt: skip
    debate = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()["id"]
    start = f"/ad/v1/w/{team}/debates/{debate}/start"
    unchecked = api.post(start, headers=auth(a.token))
    assert (unchecked.status_code, code_of(unchecked)) == (409, "AGENT_NOT_VERIFIED")
    sends = len(remote.state.sends)
    member = check(api, b, team, name)  # a member compares the card, but sends no credential
    assert (member.status_code, code_of(member)) == (403, "OWNER_REQUIRED")  # ruling F45
    assert len(remote.state.sends) == sends
    checked = check(api, a, team, name)  # the registrant may probe
    assert checked.status_code == 200 and checked.json()["status"] == "healthy", checked.text
    pinned = checked.json()["card_sha256"]

    remote.state.description = "A different agent now"
    changed = api.post(start, headers=auth(a.token))
    assert (changed.status_code, code_of(changed)) == (409, "AGENT_NOT_VERIFIED")
    assert changed.json()["error"]["details"] == {"reason": "card_changed"}
    shown = api.get(f"/ad/v1/w/{team}/agents/{name}", headers=auth(a.token)).json()
    assert shown["status"] == "unverified" and shown["card_sha256"] == pinned
    assert code_of(check(api, a, team, name)) == "AGENT_NOT_VERIFIED"
    assert code_of(check(api, b, team, name)) == "AGENT_NOT_VERIFIED"  # a member sees the change
    assert code_of(check(api, b, team, name, accept_card=True)) == "OWNER_REQUIRED"
    accepted = check(api, a, team, name, accept_card=True)
    assert accepted.json()["status"] == "healthy" and accepted.json()["card_sha256"] != pinned
    assert api.delete(f"/ad/v1/w/{team}/debates/{debate}", headers=auth(a.token)).status_code == 204


def test_a_debate_with_claude_code_connected_and_a2a_seats_completes(room, remote, tmp_path):
    api, a, _b, team = room
    remote_name, box = f"remote-{uuid.uuid4().hex[:6]}", f"box-{uuid.uuid4().hex[:6]}"
    assert register(api, a, team, remote_name, remote.url).status_code == 201
    assert check(api, a, team, remote_name).json()["status"] == "healthy"
    token = agent_with_token(api, a, team, box)
    body = {"topic": "Should remote agents join debates?",
            "config": {"rounds": 3, "web_search": False},
            "seats": [{"name": "Cy", "stance": "support", "kind": "claude_code"},
                      {"name": "Ada", "stance": "oppose", "kind": "connected", "agent": box},
                      {"name": "Rex", "stance": "neutral", "kind": "a2a", "agent": remote_name}]}  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()
    debate = made["id"]
    assert [s["kind"] for s in made["seats"]] == ["claude_code", "connected", "a2a"]
    assert made["seats"][2]["external"] == "127.0.0.1" and made["seats"][2]["agent"] == remote_name
    remote.state.fail_next_send = True  # the first a2a send fails once and is sent again
    started = api.post(f"/ad/v1/w/{team}/debates/{debate}/start", headers=auth(a.token))
    assert started.json()["status"] == "queued", started.text
    sends_before = len(remote.state.sends)  # the probe turn of check() above

    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log",
                          kinds="claude_code,a2a")  # fmt: skip
    deadline = time.monotonic() + 300
    try:
        while status(debate)[0] != "completed":
            assert time.monotonic() < deadline, status(debate)
            mine = take(api, team, token, wait_s=2)
            if mine.status_code == 200:
                assert answer(api, team, token, mine.json(), "Remote seats widen the room.")
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)

    assert status(debate) == ("completed", "max_rounds")
    assert events(debate, "speech.accepted") == 9
    rex = one("SELECT array_agg(t.id::text ORDER BY t.round), bool_and(t.text = %s)"
              " FROM agents_debate.turns t JOIN agents_debate.seats s ON s.id = t.seat_id"
              " WHERE t.debate_id = %s AND s.name = 'Rex' AND t.status = 'accepted'",
              REPLY, debate)  # fmt: skip
    assert len(rex[0]) == 3 and rex[1] is True  # one speech per round, the remote's own text
    sent = remote.state.sends[sends_before:]
    ids = [s["message"]["messageId"] for s in sent]
    assert len(sent) == 4 and ids[0] == ids[1] == rex[0][0] and ids[2:] == rex[0][1:]
    assert {s["message"]["contextId"] for s in sent} == {f"{debate}:{made['seats'][2]['id']}"}
    leaked = one("SELECT count(*) FROM agents_debate.events WHERE payload::text LIKE %s",
                 f"%{TOKEN}%")[0]  # fmt: skip
    assert leaked == 0
