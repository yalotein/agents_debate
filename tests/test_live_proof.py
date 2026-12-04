"""The debate the live proof plays, through the hub's own ledger the way ``runner/test_scripted_cli.py``
plays the join script: no duty skipped, no footer item dropped, the person's duties are the ones
the turn form answers, and the ledger ends with a concession, an open question and blind spots.
Also what a reader was told (the CLI's watch, the stream, an MCP page of events), the result
document's sections, what the stored events say about who took part, and the scripted A2A server
behind the product's own client. The clauses that read a run's facts are
``tests/test_live_proof_clauses.py``; the proof itself is ``docs/usage/live-proof.md``.
"""

from types import SimpleNamespace

import anyio
import pytest

from agents_debate.engine.judge import no_synthesis, parse_judge_output
from agents_debate.protocol.footer import PARSED, parse_speech
from agents_debate.protocol.ledger import apply_footer, blind, close, obligations, view
from agents_debate.protocol.result import build
from agents_debate.protocol.stages import misses
from agents_debate.providers import a2a
from scripts import live_proof_debate as D
from scripts import live_proof_support as L

#: A turn's text as the scripted CLI and the A2A server read it: the seat's letter, the stage.
OPENING = "This is a blind opening: you see no other seat's speech."
REBUTTAL = 'Directly address arguments already made. "You must answer" line.'
CLOSING = "Synthesize your case and state your final recommendation."
STAGES = {"opening": (1, OPENING), "rebuttal": (2, REBUTTAL), "closing": (3, CLOSING)}
#: What the hub puts to the person (seat D) before each of its turns.
OFFERED = {"D:opening": set(), "D:rebuttal": {("Q1", "A"), ("D1", "C")}, "D:closing": {("D1", "A")}}
LOGGED_IN = {"ready": True, "reason": ""}
NOT_LOGGED_IN = {"ready": False, "reason": "the claude CLI is not logged in for a debater"}
ROLES = ("local", "connected", "a2a", "judge", "human")
TURN = "3d251076-f76d-48eb-af29-bdcc467705f1"  # a turn's id, as the seat process logs it
IDS = {letter: f"00000000-0000-0000-0000-00000000000{n}" for n, letter in enumerate("ABJ", 1)}


def speech_of(key: str) -> str:
    """The speech of one turn: an agent's as scripted, the person's as the turn form composes it."""
    return D.TURNS[key].speech if key in D.TURNS else D.SPEECHES[key]


# The script.


def test_the_script_gives_a_concession_an_open_question_and_blind_spots():
    log: list = []
    offered = {}
    for key in D.ORDER:
        seat, stage = key.split(":")
        speech = parse_speech(speech_of(key))
        assert speech.parse == PARSED, (key, speech.code)
        shown = blind(log, seat) if stage == "opening" else log  # an opener sees no other opener
        told = obligations(shown, seat)
        assert not misses(stage, speech.footer, told), f"{key} skips a duty"
        new, dropped = apply_footer(log, seat, *STAGES[stage], speech.footer, told, set("ABCD"))
        assert dropped == 0, f"{key}: a footer item was dropped"
        offered[key] = {(duty["label"], duty["by"]) for duty in told}
        log.extend(new)
    assert {key: told for key, told in offered.items() if key in OFFERED} == OFFERED  # the form's
    log.extend(close(log))

    shown = view(log)
    assert {label: claim["status"] for label, claim in shown["claims"].items()} == {
        "A1": "conceded",
        "A2": "open",
        "B1": "contested",
        "C1": "open",
        "D1": "contested",
    }
    assert {label: q["status"] for label, q in shown["questions"].items()} == {
        "Q1": "answered", "Q2": "unanswered"}  # fmt: skip
    assert [spot["source"] for spot in shown["blind_spots"]] == [
        "unexamined_claim", "unexamined_claim", "unanswered_question"]  # fmt: skip
    _, verdict = parse_judge_output(D.VERDICT)
    # What the run looks for in the report's sections is all in the script.
    claim, question, spot = (
        shown["claims"]["A1"]["text"],
        shown["questions"]["Q2"]["text"],
        verdict["blind_spots"][0]["text"],
    )
    assert (D.REPORT[0][1] in claim and D.REPORT[2][1] == D.HALVED and D.REPORT[3][1] in question
            and D.REPORT[4][1] in spot)  # fmt: skip
    sources = {source["url"] for entry in log for source in entry.get("evidence") or []}
    assert sources == {f"https://example.org/{page}" for page in
                       ("ci-split", "flaky-tests", "full-run", "flaky-rate", "split-runs")}  # fmt: skip
    assert any(D.REPORT[1][1] in url for url in sources)  # the evidence table's row
    assert set(D.SPEECHES) | set(D.TURNS) == set(D.ORDER) and len(D.ORDER) == 12  # fmt: skip


def test_the_script_key_is_the_seat_and_the_stage_of_a_turn():
    def text(seat: str, stage: str) -> str:
        return f"## Claim ledger\nYou are seat {seat}. Your claims: none yet.\n{stage}\n"

    assert [L._key(text("C", stage)) for stage in (OPENING, REBUTTAL, CLOSING)] == [
        "C:opening", "C:rebuttal", "C:closing"]  # fmt: skip
    assert L._key("A note from the HTTP API") is None  # no seat and stage: no speech
    assert L._key(text("C", "a stage the script does not name")) is None  # a known seat, no stage
    for unknown in (text("E", OPENING), text("A", "no stage here")):
        with pytest.raises(KeyError):
            L.scripted(D.SPEECHES, unknown)  # never a default speech
    assert L.scripted(D.SPEECHES, a2a.PROBE_TEXT) == "The remote debater is here."  # agents.check


# What a reader was told.


def test_a_whole_follow_is_every_speech_and_then_the_end():
    speeches = [{"type": "speech.accepted"} for _ in D.ORDER]
    end = {"type": "debate.completed"}
    assert D.told([*speeches, end])
    assert not D.told(speeches)  # no end: the reader stopped early
    assert not D.told([*speeches[:11], end])  # a speech short
    assert not D.told(
        [*speeches[:11], {"type": "speech.failed"}, end]
    )  # a failed speech is no speech


def test_the_mcp_record_of_an_events_page_keeps_what_a_follow_is_read_from():
    class Session:  # the client's session: every call answers with one body
        def __init__(self, body: dict, failed: bool = False) -> None:
            self.body, self.failed = body, failed

        async def call_tool(self, tool: str, arguments: dict):
            return SimpleNamespace(isError=self.failed, structuredContent=self.body)

    speeches = [{"seq": seq, "type": "speech.accepted"} for seq in range(19, 31)]
    end = {"seq": 78, "type": "debate.completed"}
    call = [("debate_events", {"debate_id": "d"})]
    (record,) = anyio.run(D.asked, Session({"items": [*speeches, end], "last_seq": 78}), call)
    assert record["tool"] == "debate_events" and record["arguments"] == {"debate_id": "d"}
    assert record["error"] is None and D.told(record["items"])  # the whole debate, in one page
    (short,) = anyio.run(D.asked, Session({"items": speeches, "last_seq": 30}), call)
    assert not D.told(short["items"])  # a page that stops before the end
    (failed,) = anyio.run(D.asked, Session({"error": {"code": "NOT_FOUND"}}, failed=True), call)
    assert failed["error"] == {"code": "NOT_FOUND"} and failed["items"] == []  # no page came
    (other,) = anyio.run(D.asked, Session({"id": "d", "status": "draft"}), [("debate_create", {})])
    assert other["id"] == "d" and "items" not in other  # only a page of events keeps its items


# The result document.


def reply(letter: str, round_: int, move: str, text: str) -> dict:
    return {"seat_id": IDS[letter], "round": round_, "move": move, "text": text, "evidence": [],
            "answered_round": None, "withdrawn_round": None}  # fmt: skip


def document() -> dict:
    """A result as ``result.get`` answers it (the document, the markdown, the time), every section
    filled: the product's own builder on rows in the shape ``ledger.get`` returns."""
    source = {"url": "https://example.org/ci-split", "title": "CI split report", "cited": True,
              "reachable": None, "grounded": None, "contradicted": False}  # fmt: skip
    ledger = {
        "claims": [
            {"label": "A1", "seat_id": IDS["A"], "round": 1, "text": "CI time halves.", "status": "conceded",
             "evidence": [source], "replies": [reply("B", 2, "rebut", "Unit only."), reply("A", 2, "concede", "Fair.")]},
            {"label": "B1", "seat_id": IDS["B"], "round": 1, "text": "Hides failures.", "status": "contested",
             "evidence": [], "replies": [reply("A", 2, "rebut", "No data.")]},
        ],  # fmt: skip
        "questions": [{"label": "Q1", "seat_id": IDS["A"], "to_seat_id": None, "claim": None, "round": 2,
                       "text": "Hidden?", "status": "unanswered"}],  # fmt: skip
        "blind_spots": [{"source": "unanswered_question", "text": "Hidden?", "basis": ["Q1"]}],
    }
    seats = [{"id": IDS[letter], "name": letter, "stance": stance, "kind": "claude_code", "speeches": 1}
             for letter, stance in (("A", "support"), ("B", "oppose"), ("J", "judge"))]  # fmt: skip
    speeches = [{"seat_id": IDS[letter], "round": 1, "ledger_parse": "absent"} for letter in "AB"]
    debate = {"id": "00000000-0000-0000-0000-0000000000dd", "topic": D.TOPIC, "language": "en",
              "status": "completed", "status_reason": "max_rounds", "rounds": 3,
              "config": {"web_search": False}}  # fmt: skip
    doc = build(debate, seats, ["opening", "rebuttal", "closing"], speeches, ledger,
                no_synthesis("JUDGE_ABSENT"), (1, 40))  # fmt: skip
    return {**doc.model_dump(mode="json"), "markdown": "# result", "created_at": "2026-11-26T00:00:00Z"}  # fmt: skip


def test_a_full_document_holds_every_section():
    assert L.sections(document()) == {
        "schema": L.SCHEMA, "claims": 2, "evidence": 1, "concessions": 1, "open_questions": 1,
        "blind_spots": 1}  # fmt: skip
    assert L.document_holds(L.sections(document()))


# The stored events, and the scripted A2A server.


def test_what_the_stored_events_say_about_who_took_part():
    seats = {role: f"{role}-id" for role in ROLES}

    def event(seq, kind, role, **payload):
        return {"seq": seq, "type": kind, "seat_id": seats.get(role), "payload": payload}

    facts = L.blank(NOT_LOGGED_IN) | {"seats": seats, "connected": {"mode": "600"}}
    faces = facts["faces"]
    # fmt: off
    faces["cli"]["intervention"] = {"call": "debates say", "ok": True, "intervention_id": "i-cli"}
    faces["mcp"]["intervention"] = {"call": "debate_intervene", "ok": True, "intervention_id": "i-mcp"}
    items = [
        event(19, "speech.accepted", "local", turn_id="t1"),
        event(20, "speech.accepted", "a2a", turn_id="t2"),
        event(21, "speech.failed", "connected", turn_id=TURN, code="AGENT_TIMEOUT"),
        event(22, "intervention.delivered", "a2a", intervention_id="i-cli", turn_id="t2"),
        event(23, "speech.accepted", "human", turn_id="t4",
              footer={"answers": [{"question": "Q1", "text": "Unit first."}],
                      "replies": [{"claim": "D1", "move": "clarify", "text": "Kept."}]}),
        event(24, "speech.accepted", "human", turn_id="t5"),  # a footer the ledger could not read
    ]
    log = f"waiting for a turn ...\nturn {TURN} (round 1, opening) ...\nsubmitted\n"
    line = 'INFO:     127.0.0.1:52005 - "%s /ad/v1/w/me/turns/%s/speech HTTP/1.1" %s\n'
    access = (  # the service's own log: the seat's submit, and lines that are not one
        line % ("POST", TURN, "200 OK")
        + line % ("POST", TURN, "200 OK")
        + line % ("GET", "00000000-0000-0000-0000-0000000000fd", "200 OK")
        + line % ("POST", "00000000-0000-0000-0000-0000000000ff", "409 Conflict")
        + 'INFO:     127.0.0.1:52005 - "POST /ad/v1/w/team_x/debates/d/turns/00000000-0000-0000-0000-0000000000fe/speech HTTP/1.1" 200 OK\n'
        + 'INFO:     127.0.0.1:52005 - "POST /ad/v1/w/me/turns/next HTTP/1.1" 200 OK\n'
    )
    assert L.served(access) == [TURN] and L.served("") == []  # once, whatever else the log holds
    sends = [{"message": {"contextId": "d:a2a-id", "messageId": "t2"}}, {"message": {"contextId": "probe", "messageId": "p1"}}]  # the check's own turn
    # fmt: on
    L.took_part(facts, "d", items, log, access, sends, {"status": "healthy"})
    assert facts["speeches"] == {"accepted": 4, "failed": 1, "seqs": [19, 20, 23, 24],
                                 "by_seat": {"local-id": 1, "a2a-id": 1, "human-id": 2}}  # fmt: skip
    assert facts["human"] == {"speeches": 2, "answers": 1, "moves": 1}
    assert faces["cli"]["intervention"]["ok"] is True  # handed to a speaker
    assert faces["mcp"]["intervention"]["ok"] is False  # posted, never handed on
    assert facts["connected"] == {
        "mode": "600",
        "turns": [TURN],
        "speeches": [],
        "served": [TURN],
    }  # it failed
    assert facts["a2a"] == {"sdk": facts["a2a"]["sdk"], "binding": "HTTP+JSON 1.0 on loopback",
                            "healthy": True, "sends": 1, "contexts": ["d:a2a-id"],
                            "message_ids": ["t2"]}  # fmt: skip
    assert facts["a2a"]["sdk"]  # the official SDK's own version


def test_the_scripted_a2a_server_answers_the_product_client(monkeypatch):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    with L.remote(D.SPEECHES) as server:  # the tests' server on the official SDK, on loopback
        made = a2a.A2AProvider()
        made.deadline_s = 30
        made.turn = lambda: {"id": "turn-c1", "round": 1, "stage": "opening", "debate_id": "d-1",
                             "seat_id": "s-1"}  # fmt: skip
        card_url = a2a.card_url_of(server.url)
        pinned = a2a.pin(a2a.fetch_card(card_url)[0], card_url)
        made.remote = a2a.Remote(pinned["interface_url"], pinned["auth_scheme"],
                                 pinned["auth_header"], server.token)  # fmt: skip
        assert made.call_agent(a2a.PROBE_TEXT).result == "The remote debater is here."
        speech = parse_speech(
            made.call_agent(f"You are seat C.\n{OPENING}", system_prompt="the rules").result
        )
        assert speech.parse == PARSED and [c["text"] for c in speech.footer["claims"]] == [
            "The flaky-test rate decides whether a split helps."]  # fmt: skip
        message = server.state.sends[-1][
            "message"
        ]  # the turn the product sent: one context per seat
        assert (message["contextId"], message["messageId"]) == ("d-1:s-1", "turn-c1")
        assert "You are seat C." in message["parts"][0]["text"]
