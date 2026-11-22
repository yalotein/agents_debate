"""Publish on real services (gate tier 2; plan row 8.3; design 12 sections 9.3 to 9.7, 9.9 steps
2 to 7).

An ended debate in a team, with a human seat: one agreed claim with a source, one conceded claim,
one contested claim with a source, the human seat's claim, questions from a seat, the room and the
person, and a decided verdict. Its host publishes it over HTTP with her own credential; another
member recalls it through agents_memory: the agreed line under decided with its label, the
ruled-out line, the contested claim with its sources, no word the person wrote and no verdict (it
may quote her). Publishing again over the CLI and over MCP writes nothing twice and returns the
same publication; the result document shows it. A second host is refused while the first owns an
unfinished publish; a member who is not a host and a non-member are refused; a draft has nothing
to publish, and no follow-up can start from it. A follow-up of the published debate recalls it
first, whatever its topic, and carries its open claims and questions into its result.
"""

import json
import os
import subprocess
import sys
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from agents_debate.identity import Platform
from agents_debate.memory import MemoryFrontDoor
from agents_debate.protocol.result import build
from tests import test_publish as fixture
from tests.service.support import join, new_team, person, serving
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
SEATS = [
    {"name": "Lin", "stance": "support", "kind": "claude_code"},
    {"name": "Omar", "stance": "oppose", "kind": "claude_code"},
    {"name": "Hana", "stance": "neutral", "kind": "human"},
    {"name": "Judy", "stance": "judge", "kind": "claude_code"},
]


def auth(who) -> dict:
    return {"Authorization": f"Bearer {who.token}"}


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as client:
        yield client


def ended(api, host, team: str) -> str:
    """A debate that ended with the scripted ledger of ``tests/test_publish.py``."""
    made = api.post(f"/ad/v1/w/{team}/debates", headers=auth(host),
                    json={"topic": f"A four-day week? {uuid.uuid4().hex[:6]}", "seats": SEATS})  # fmt: skip
    assert made.status_code == 201, made.text
    debate = made.json()
    ids = dict(
        zip((fixture.A, fixture.B, fixture.H, fixture.J), (s["id"] for s in debate["seats"]))
    )
    seats = [{**s, "id": ids[s["id"]]} for s in fixture.SEATS]
    ledger = json.loads(json.dumps(fixture.LEDGER), object_hook=lambda o: {
        k: ids.get(v, v) if k.endswith("seat_id") else v for k, v in o.items()})  # fmt: skip
    doc = build({"id": debate["id"], "topic": debate["topic"], "language": "en",
                 "status": "completed", "status_reason": "max_rounds", "rounds": 3, "config": {}},
                seats, ["opening"], [], ledger, fixture.VERDICT, (1, 1))  # fmt: skip
    with connect("owner") as conn:
        conn.execute("UPDATE agents_debate.debates SET status = 'completed', ended_at = now()"
                     " WHERE id = %s", (debate["id"],))  # fmt: skip
        conn.execute("INSERT INTO agents_debate.results (debate_id, tenant, document, markdown)"
                     " VALUES (%s, %s, %s::jsonb, '')",
                     (debate["id"], team, doc.model_dump_json()))  # fmt: skip
    return debate["id"]


def owner_rows(sql: str, *args) -> list:
    with connect("owner") as conn:
        return conn.execute(sql, args).fetchall()


def test_a_host_publishes_once_with_her_own_credential_and_a_member_recalls_it(api):
    owner, host, member, outsider = person(), person(), person(), person()
    team = new_team(owner)
    join(owner, team, host)
    join(owner, team, member)
    debate = ended(api, host, team)
    url = f"/ad/v1/w/{team}/debates/{debate}/memory-publication"

    assert api.post(url, headers=auth(member)).json()["error"]["code"] == "HOST_REQUIRED"
    refused = api.post(f"/ad/v1/w/{team}/debates/{debate}/memory-publication",
                       headers=auth(outsider))  # fmt: skip
    assert refused.json()["error"]["code"] == "WORKSPACE_NOT_AVAILABLE"

    done = api.post(url, headers=auth(host))
    assert done.status_code == 200, done.text
    publication = done.json()
    assert (publication["investigation_id"], publication["by"]) == (debate, host.user_id)
    assert publication["counts"] == {"findings": 5, "open": 4, "ruled_out": 1, "sources": 2}

    door = MemoryFrontDoor(Platform())
    recalled = door.call("recall_investigation", member.token, team,
                         {"investigation_id": debate, "budget_chars": 8000})  # fmt: skip
    decided, still_open = recalled["decided"], recalled["still_open"]
    text = json.dumps(recalled, ensure_ascii=False)
    assert any(line.startswith("[A1 agreed] Lin (support): Sick leave fell") for line in decided)
    assert any(line.startswith("Ruled out: [B1] Omar (oppose): Output always falls.")
               for line in decided)  # fmt: skip
    assert any(line.startswith("[A2 contested] Lin (support): Morale rose.") for line in still_open)
    for withheld in ("My team hated it", "Who pays", "Can I opt out", "[verdict", "Nobody asked"):
        assert withheld not in text, withheld

    def written() -> int:
        listed = door.call("list_investigations", member.token, team, {"limit": 100})
        return next(i["finding_count"] for i in listed["investigations"] if i["id"] == debate)

    before = written()
    with serving() as base:  # again over the CLI and over MCP: the same publication, no new rows
        env = {**os.environ, "AGENTS_DEBATE_URL": base, "AGENTS_MEMORY_API_KEY": host.token}
        cli = subprocess.run([sys.executable, "-m", "agents_debate", "--json", "--workspace", team,
                              "memory", "publish", debate], env=env, capture_output=True,
                             text=True, timeout=60)  # fmt: skip
        assert cli.returncode == 0, cli.stderr
        assert json.loads(cli.stdout) == publication
        mcp = {"Accept": "application/json, text/event-stream", **auth(owner)}
        called = httpx.post(f"{base}/ad/v1/mcp", headers=mcp, timeout=30, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "debate_publish_memory",
                       "arguments": {"debate_id": debate, "workspace_id": team}}})  # fmt: skip
        assert called.json()["result"]["structuredContent"] == publication
    assert written() == before
    events = owner_rows("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                        " AND type = 'memory.published'", debate)  # fmt: skip
    assert [payload for (payload,) in events] == [publication]
    audit = owner_rows("SELECT actor_user_id FROM agents_debate.audit_log WHERE target = %s"
                       " AND action = 'memory.published'", debate)  # fmt: skip
    assert audit == [(host.user_id,)]
    result = api.get(f"/ad/v1/w/{team}/debates/{debate}/result", headers=auth(member)).json()
    assert result["memory"]["published"] == publication

    # A follow-up (B7, B8): it records its parent, recalls it first whatever its topic, and
    # carries the parent's open claims and questions into its result.
    follow = api.post(f"/ad/v1/w/{team}/debates", headers=auth(member), json={
        "topic": "Something else entirely", "seats": SEATS[:2], "from_debate_id": debate,
        "start": True}).json()  # fmt: skip
    assert follow["from_debate_id"] == debate and follow["status"] == "queued", follow
    (event,) = owner_rows("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                          " AND type = 'memory.recalled'", follow["id"])[0]  # fmt: skip
    assert event["investigations"][0]["id"] == debate
    assert [(c["label"], c["state"]) for c in event["carried"]] == [
        ("A2", "contested"), ("Q1", "unanswered")]  # fmt: skip
    api.post(f"/ad/v1/w/{team}/debates/{follow['id']}/stop", headers=auth(member))
    ended_follow = api.get(f"/ad/v1/w/{team}/debates/{follow['id']}/result", headers=auth(member))
    assert ended_follow.json()["carried"] == event["carried"]


def test_a_second_host_is_refused_while_the_first_owns_the_publish_and_a_draft_waits(api):
    owner, host = person(), person()
    team = new_team(owner)
    join(owner, team, host)
    debate = ended(api, host, team)
    owner_rows("UPDATE agents_debate.debates SET meta = '{\"memory\": {\"publisher\": \"%s\"}}'"
               " WHERE id = %%s RETURNING id" % host.user_id, debate)  # fmt: skip
    refused = api.post(f"/ad/v1/w/{team}/debates/{debate}/memory-publication", headers=auth(owner))
    assert refused.status_code == 409, refused.text
    assert refused.json()["error"]["details"]["publisher"] == host.user_id
    listed = MemoryFrontDoor(Platform()).call(
        "list_investigations", owner.token, team, {"limit": 100}
    )
    assert debate not in {i["id"] for i in listed["investigations"]}  # nothing was written

    draft = api.post("/ad/v1/w/me/debates", headers=auth(host),
                     json={"topic": "Not over yet", "seats": SEATS[:2]}).json()  # fmt: skip
    waiting = api.post(f"/ad/v1/w/me/debates/{draft['id']}/memory-publication", headers=auth(host))
    assert waiting.json()["error"]["code"] == "RESULT_NOT_READY"
    early = api.post("/ad/v1/w/me/debates", headers=auth(host), json={
        "topic": "Too early", "seats": SEATS[:2], "from_debate_id": draft["id"]})  # fmt: skip
    assert early.json()["error"]["code"] == "DEBATE_STATE_CONFLICT"
