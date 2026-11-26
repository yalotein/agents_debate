"""The runner stores the claim ledger in each speech's accept transaction (row 7.2).

Design 10 section 5: from Wave 7 the ledger rows join the transaction that accepts the speech.
Ada claims A1 in the opening; Bo rebuts it and asks Ada Q1 in the next round (an opener is not
shown A1); Ada answers Q1 and ignores the attack; the close
then marks A1 unanswered. The rows, their events and the turn's stored obligations must agree
with the engine's ledger, and ``ledger.get`` shows them to a member and to no one else. The
debate is made through the API and its speeches accepted by the runner's own code. Gate tier 2.
"""

import json
import threading
import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient

from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.engine.accept import ledgered, speech_message
from agents_debate.faces.http import create_app
from agents_debate.protocol.ledger import close, obligations
from agents_debate.runner import accepted, drive, ledger as booked, store
from tests.runner.support import one
from tests.service.support import new_team, person
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def footer(**items) -> str:
    return "Prose.\n\n```json\n" + json.dumps({"position": "p", "claims": [], "replies": [],
                                               **items}) + "\n```"  # fmt: skip


def rows(query, *params):
    with connect("owner") as conn:
        return conn.execute(query, params).fetchall()


def test_the_ledger_rows_land_with_the_speech_that_moved_them():
    host, outsider = person(), person()
    team = new_team(host)
    new_team(outsider)
    with TestClient(create_app()) as api:
        ledger_round_trip(api, host, outsider, team)


def ledger_round_trip(api, host, outsider, team):
    made = api.post(f"/ad/v1/w/{team}/debates", headers={"Authorization": f"Bearer {host.token}"},
                    json={"topic": "Should tests be fast?", "start": True,
                          "config": {"rounds": 3, "web_search": False},
                          "seats": [{"name": "Ada", "stance": "support", "kind": "claude_code"},
                                    {"name": "Bo", "stance": "oppose", "kind": "claude_code"}]})  # fmt: skip
    assert made.status_code == 201, made.text
    debate = made.json()["id"]
    one("UPDATE agents_debate.debates SET queued_at = '-infinity' WHERE id = %s RETURNING id",
        debate)  # fmt: skip
    claim = store.claim(f"test-runner-{uuid.uuid4().hex[:8]}", ["claude_code"])
    assert claim is not None and claim.debate_id == debate
    try:
        seats = dict(rows("SELECT name, id::text FROM agents_debate.seats WHERE debate_id = %s",
                          debate))  # fmt: skip
        driver = drive.Driver(claim, threading.Event())
        driver.letters = {"A": seats["Ada"], "B": seats["Bo"]}
        state = create_initial_state("Should tests be fast?", [{"name": "Ada"}, {"name": "Bo"}], {})
        turns = {}

        def say(name, round_, stage, text):
            state["current_round"], state["current_stage"] = round_, stage
            agent = SimpleNamespace(
                name=name, last_obligations=obligations(state["ledger"], name[0])
            )
            message = speech_message(agent, text, state, [])
            state["ledger"] = ledgered(agent, message, state, state["ledger"])
            turn = {"seat": name, "round": round_, "seat_id": seats[name], "offered": False,
                    "stage": stage.value}  # fmt: skip
            with store.held(claim) as conn:
                turn["id"] = driver._open(conn, turn, None)["id"]
                accepted.speech(  # the driver's accept transaction (runner/accepted.py)
                    conn, claim, turn, [message], state, None, driver.logged, driver.letters
                )
            driver.logged = len(state["ledger"])
            turns[(name, round_)] = turn["id"]

        say("Ada", 1, DebateStage.OPENING, footer(
            claims=[{"text": "CI time halves.", "sources": [1]}],
            sources=[{"url": "https://a.example/ci"}]))  # fmt: skip
        say("Bo", 2, DebateStage.REBUTTAL, footer(
            replies=[{"claim": "A1", "move": "rebut", "text": "Only for unit tests.",
                      "sources": [1]}],
            sources=[{"url": "https://b.example/suite"}],
            open_questions=[{"text": "Which suite?", "to": "A", "claim": "A1"}]))  # fmt: skip
        say("Ada", 3, DebateStage.REBUTTAL, footer(answers=[{"question": "Q1", "text": "All."}]))
        with store.held(claim) as conn:
            booked.write(conn, claim, close(state["ledger"]), driver.letters)

        assert rows("SELECT label, status, seat_id::text FROM agents_debate.claims"
                    " WHERE debate_id = %s", debate) == [("A1", "unanswered", seats["Ada"])]  # fmt: skip
        assert rows("SELECT r.move, r.seat_id::text, r.answered_round FROM agents_debate.replies r"
                    " WHERE r.debate_id = %s", debate) == [("rebut", seats["Bo"], None)]  # fmt: skip
        (question,) = rows("SELECT label, seat_id::text, to_seat_id::text, status,"
                           " answered_seq IS NOT NULL, claim_id IS NOT NULL"
                           " FROM agents_debate.questions WHERE debate_id = %s", debate)  # fmt: skip
        assert question == ("Q1", seats["Bo"], seats["Ada"], "answered", True, True)
        assert rows("SELECT source, basis, created_by FROM agents_debate.blind_spots"
                    " WHERE debate_id = %s", debate) == [("unanswered_attack", ["A1"], "hub")]  # fmt: skip
        told = [{"label": "A1", "by": "B"}, {"label": "Q1", "by": "B"}]
        assert rows("SELECT obligations FROM agents_debate.turns WHERE id = %s",
                    turns[("Ada", 3)]) == [(told,)]  # fmt: skip
        events = [t for (t,) in rows("SELECT type FROM agents_debate.events WHERE debate_id = %s"
                                     " ORDER BY seq", debate)]  # fmt: skip
        moved = ("speech.", "claim.", "reply.", "question.", "blind_spot.")
        assert [t for t in events if t.startswith(moved)] == [
            "speech.accepted", "claim.added",
            "speech.accepted", "reply.added", "claim.status_changed", "question.added",
            "speech.accepted", "question.answered",
            "claim.status_changed", "blind_spot.added",
        ]  # fmt: skip
        payload = rows("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                       " AND type = 'speech.accepted' ORDER BY seq DESC LIMIT 1", debate)[0][0]  # fmt: skip
        assert payload["ledger"] == {"dropped": 0, "obligations": told,  # Q1 answered, A1 not
                                     "misses": ["OBLIGATION_SKIPPED"]}  # fmt: skip
        # Row 7.4: the evidence states ride with the speech and its ledger rows; checks were off
        # and the seat's tools unseen, so reachable and grounded read "not checked".
        cited = {"url": "https://a.example/ci", "title": "", "cited": True, "reachable": None,
                 "grounded": None}  # fmt: skip
        first = rows("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                     " AND type = 'speech.accepted' ORDER BY seq LIMIT 1", debate)[0][0]  # fmt: skip
        assert first["evidence"] == [cited]
        assert rows("SELECT evidence FROM agents_debate.claims WHERE debate_id = %s",
                    debate) == [([cited],)]  # fmt: skip

        path = f"/ad/v1/w/{team}/debates/{debate}/ledger"
        got = api.get(path, headers={"Authorization": f"Bearer {host.token}"})
        assert got.status_code == 200, got.text
        body = got.json()
        (a1,) = body["claims"]
        assert (a1["label"], a1["status"], a1["seat_id"]) == ("A1", "unanswered", seats["Ada"])
        # Bo's standing rebut cites a source of its own: A1's source is contradicted.
        assert a1["evidence"] == [{**cited, "contradicted": True}]
        assert a1["replies"][0]["evidence"][0]["url"] == "https://b.example/suite"
        assert [(r["move"], r["seat_id"]) for r in a1["replies"]] == [("rebut", seats["Bo"])]
        assert [(q["label"], q["claim"], q["status"]) for q in body["questions"]] == [
            ("Q1", "A1", "answered")]  # fmt: skip
        assert body["blind_spots"] == [
            {"source": "unanswered_attack", "text": "CI time halves.", "basis": ["A1"]}]  # fmt: skip
        refused = api.get(path, headers={"Authorization": f"Bearer {outsider.token}"})
        assert refused.json()["error"]["code"] == "WORKSPACE_NOT_AVAILABLE"
    finally:
        one("UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL WHERE id = %s"
            " RETURNING id", debate)  # fmt: skip
