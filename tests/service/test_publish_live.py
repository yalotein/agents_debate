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
to publish, and no follow-up can start from it. Only a host may start a follow-up (ruling F86).
A follow-up of the published debate recalls it first, whatever its topic, and carries its open
claims and questions into its result; a follow-up of a debate never published still recalls the
others. A record longer than AM's per-credential limit (50 a minute, the default the gate runs)
is published across the wait, each attempt resuming where the last stopped, and a retry may not
change ``include``. A follow-up of a published debate whose record is larger than a small budget
still recalls its lines: agents_memory packs the coded items first and the lines last under the
one budget, so recall at start asks for the whole investigation and keeps the lines itself.
"""

import json
import os
import subprocess
import sys
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from agents_debate.engine.judge import no_synthesis
from agents_debate.faces.cli import Client
from agents_debate.faces.compose import _publish
from agents_debate.faces.http import create_app
from agents_debate.identity import Platform
from agents_debate.memory import MemoryFrontDoor
from agents_debate.service.recall import LINE_CHARS
from tests import test_publish as fixture
from tests.service import support
from tests.service.support import join, new_team, person, serving
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
SEATS = [{k: s[k] for k in ("name", "stance", "kind")} for s in fixture.SEATS]
THREE = [
    {"id": fixture.A, "name": "Lin", "stance": "support", "kind": "claude_code"},
    {"id": fixture.B, "name": "Omar", "stance": "oppose", "kind": "claude_code"},
    {"id": fixture.J, "name": "Kai", "stance": "neutral", "kind": "claude_code"},
]


def auth(who) -> dict:
    return {"Authorization": f"Bearer {who.token}"}


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as client:
        yield client


def ended(api, host, team: str) -> str:
    """A debate that ended with the scripted ledger of ``tests/test_publish.py``."""
    topic = f"A four-day week? {uuid.uuid4().hex[:6]}"
    return support.ended(api, host, team, topic, fixture.SEATS, fixture.LEDGER, fixture.VERDICT)[0]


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
    for withheld in ("My team hated it", "Who pays", "Can I opt out", "[verdict", "Nobody asked",
                     "Bob"):  # fmt: skip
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

    # A follow-up (B7, B8) is the host's (ruling F86): a member who is not a host is refused
    # and nothing is made for her. Started by the host, it records its parent, recalls it first
    # whatever its topic, and carries the parent's open claims and questions into its result.
    refused = api.post(f"/ad/v1/w/{team}/debates", headers=auth(member), json={
        "topic": "Something else entirely", "seats": SEATS[:2], "from_debate_id": debate,
        "start": True})  # fmt: skip
    assert (refused.status_code, refused.json()["error"]["code"]) == (
        403,
        "HOST_REQUIRED",
    ), refused.text
    follow = api.post(f"/ad/v1/w/{team}/debates", headers=auth(host), json={
        "topic": "Something else entirely", "seats": SEATS[:2], "from_debate_id": debate,
        "start": True}).json()  # fmt: skip
    assert follow["from_debate_id"] == debate and follow["status"] == "queued", follow
    (event,) = owner_rows("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                          " AND type = 'memory.recalled'", follow["id"])[0]  # fmt: skip
    assert event["investigations"][0]["id"] == debate
    assert [(c["label"], c["state"], c["text"]) for c in event["carried"]] == [
        ("A2", "contested", "Lin (support): Morale rose."),
        ("Q1", "unanswered", "Omar: What about shifts?")]  # fmt: skip
    api.post(f"/ad/v1/w/{team}/debates/{follow['id']}/stop", headers=auth(host))
    # Each item also holds how its own label ended in the follow-up (I-039): nobody spoke there,
    # so this debate's ledger never touched either.
    carried = [{**c, "own_state": "not_examined", "own_label": None} for c in event["carried"]]
    url = f"/ad/v1/w/{team}/debates/{follow['id']}/result"
    assert api.get(url, headers=auth(host)).json()["carried"] == carried
    # A result stored before that state has it read from the ledger on each read.
    owner_rows("UPDATE agents_debate.results SET document = jsonb_set(document, '{carried}',"
               " (SELECT coalesce(jsonb_agg(c - 'own_state'), '[]'::jsonb) FROM"
               " jsonb_array_elements(document->'carried') c)) WHERE debate_id = %s"
               " RETURNING debate_id", follow["id"])  # fmt: skip
    assert api.get(url, headers=auth(host)).json()["carried"] == carried

    # A follow-up of a debate that was never published: memory does not know the parent, and
    # the published debate its topic matches is still recalled, under its own title.
    unpublished = ended(api, host, team)
    follow = api.post(f"/ad/v1/w/{team}/debates", headers=auth(host), json={
        "topic": "The four-day week, once more", "seats": SEATS[:2],
        "from_debate_id": unpublished, "start": True}).json()  # fmt: skip
    (event,) = owner_rows("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                          " AND type = 'memory.recalled'", follow["id"])[0]  # fmt: skip
    assert (event["status"], event["carried"]) == ("ok", []), event
    assert [i["id"] for i in event["investigations"]] == [debate]
    title = next(i["title"] for i in event["investigations"])
    assert title.startswith("A four-day week? ") and all(
        f'"{title}" (20' in x for x in event["lines"]
    )
    api.post(f"/ad/v1/w/{team}/debates/{follow['id']}/stop", headers=auth(host))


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


def test_a_record_longer_than_the_rate_limit_is_published_across_the_wait(api, capsys):
    """W8-01, W8-06: 61 calls against AM's default 50 a minute for one credential."""
    owner, host = person(), person()
    team = new_team(owner)
    join(owner, team, host)
    claims = [{"label": f"A{n}", "seat_id": fixture.A, "round": 1, "text": f"Point {n} holds.",
               "evidence": [], "status": "agreed", "replies": []} for n in range(1, 61)]  # fmt: skip
    topic = f"Sixty points {uuid.uuid4().hex[:6]}"
    debate = support.ended(api, host, team, topic, fixture.SEATS[:2],
                           {"claims": claims, "questions": [], "blind_spots": []},
                           no_synthesis("JUDGE_ABSENT"))[0]  # fmt: skip
    url = f"/ad/v1/w/{team}/debates/{debate}/memory-publication"

    limited = api.post(url, headers=auth(host))
    assert limited.status_code == 429, limited.text
    assert limited.headers["Retry-After"] == "60"
    details = limited.json()["error"]["details"]
    assert details["calls"] == 61 and 0 < details["done"] < 61, details
    other = api.post(url, headers=auth(host), json={"include": ["agreed", "human_text"]})
    assert other.status_code == 409 and other.json()["error"]["details"]["include"] == [
        "agreed", "blind_spots", "conceded", "contested", "evidence", "open_questions",
        "unanswered", "verdict"]  # fmt: skip

    with serving() as base:  # what `agents-debate run` does at the end: it waits AM out
        _publish(Client(base, host.token, "en"), debate, team, "en")
    said = capsys.readouterr().err
    assert "Memory asks to slow down" in said, said
    assert "Published to memory: 60 findings (0 open), 0 ruled out, 0 sources." in said, said
    listed = MemoryFrontDoor(Platform()).call(
        "list_investigations", owner.token, team, {"limit": 9}
    )
    assert [i["finding_count"] for i in listed["investigations"] if i["id"] == debate] == [60]


def test_a_follow_up_recalls_a_parent_whose_record_outgrows_a_small_budget(api):
    """K:SVC-1: agents_memory packs the coded items first and the two lists agents_debate reads
    last, under the one ``budget_chars``. A parent whose items come to more than the 8,000 the
    wave asked gave its follow-up no line at all (``status`` ``none``, "nothing matched" on a
    published parent) while the answer still held every item agents_debate never reads. Recall at
    start now asks for the whole investigation and keeps the lines itself: each still-open line
    with its code, then as many decided lines as the design's 4,000 characters hold."""
    owner, host = person(), person()
    team = new_team(owner)
    join(owner, team, host)
    text = ("The pilot held for every team that kept its hours: sick leave and output both"
            " stayed flat. " * 2).strip()  # fmt: skip
    ledger = {"claims": [
        *(fixture.claim(f"A{n}", fixture.A, "agreed", text) for n in range(1, 13)),
        *(fixture.claim(f"B{n}", fixture.B, "contested", text) for n in range(1, 13)),
        *(fixture.claim(f"C{n}", fixture.J, "conceded", text) for n in range(1, 13)),
    ], "questions": [], "blind_spots": []}  # fmt: skip
    topic = f"Twelve points thrice {uuid.uuid4().hex[:6]}"
    debate = support.ended(api, host, team, topic, THREE, ledger, no_synthesis("JUDGE_ABSENT"))[0]
    done = api.post(f"/ad/v1/w/{team}/debates/{debate}/memory-publication", headers=auth(host))
    assert (done.status_code, done.json()["counts"]["findings"]) == (200, 24), done.text
    follow = api.post(f"/ad/v1/w/{team}/debates", headers=auth(host), json={
        "topic": "Something else entirely", "seats": SEATS[:2], "from_debate_id": debate,
        "start": True}).json()  # fmt: skip
    (event,) = owner_rows("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                          " AND type = 'memory.recalled'", follow["id"])[0]  # fmt: skip
    api.post(f"/ad/v1/w/{team}/debates/{follow['id']}/stop", headers=auth(host))
    assert (event["status"], event["investigations"]) == ("ok", [{"id": debate, "title": topic}])
    lines, gaps = event["lines"], event["gaps"]
    assert len(gaps) == len(lines)
    said = [line.split("): ", 1)[1] for line in lines]  # each as AM gave it, the trust label off
    open_ = [item for item, code in zip(said, gaps) if code]
    assert [item.partition("]")[0] + "]" for item in open_] == [
        f"[B{n} contested]" for n in range(1, 13)
    ]  # fmt: skip
    assert [code for code in gaps if code] == ["no_provenance"] * 12
    agreed = [item for item in said if item.startswith("[A")]
    assert [item.partition("]")[0] + "]" for item in agreed] == [
        f"[A{n} agreed]" for n in range(1, 7)
    ]  # fmt: skip
    assert not [item for item in said if "Ruled out:" in item]  # the first that did not fit
    spent = sum(len(item) + 4 for item in said)
    assert spent <= LINE_CHARS < spent + 246
