"""The live proof's pure parts (``scripts/live_proof_support.py``), without a stack or a browser.

The debate its script plays, through the hub's own ledger the way ``runner/test_scripted_cli.py``
plays the join script: no duty skipped, no footer item dropped, the person's duties are the ones
the turn form answers, and the ledger ends with a concession, an open question and blind spots.
The clauses read a run's facts: false for an empty section, a wrong schema, a missing recall, one
member in both browsers or one browser object for both; true for a good bundle. The exit is 3
only when the missing debater login left the local Claude Code seat out, and 1 for anything
else; that seat is never true without the login. Also here: what the stored events say about who
took part, the redactor, where the bundle goes, and the scripted A2A server behind the product's
own client. The proof itself is ``docs/usage/live-proof.md``.
"""

import socket
import sys
from pathlib import Path

import pytest

from agents_debate.engine.judge import no_synthesis, parse_judge_output
from agents_debate.protocol.footer import PARSED, parse_speech
from agents_debate.protocol.ledger import apply_footer, blind, close, obligations, view
from agents_debate.protocol.result import build
from agents_debate.protocol.stages import misses
from agents_debate.providers import a2a
from scripts import live_proof_support as L
from tests.service.support import am_root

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
    return L.TURNS[key].speech if key in L.TURNS else L.SPEECHES[key]


# The script.


def test_the_script_gives_a_concession_an_open_question_and_blind_spots():
    log: list = []
    offered = {}
    for key in L.ORDER:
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
    _, verdict = parse_judge_output(L.VERDICT)
    # What the run looks for in the report's sections is all in the script.
    claim, question, spot = (
        shown["claims"]["A1"]["text"],
        shown["questions"]["Q2"]["text"],
        verdict["blind_spots"][0]["text"],
    )
    assert (L.REPORT[0][1] in claim and L.REPORT[2][1] == L.HALVED and L.REPORT[3][1] in question
            and L.REPORT[4][1] in spot)  # fmt: skip
    sources = {source["url"] for entry in log for source in entry.get("evidence") or []}
    assert sources == {f"https://example.org/{page}" for page in
                       ("ci-split", "flaky-tests", "full-run", "flaky-rate", "split-runs")}  # fmt: skip
    assert any(L.REPORT[1][1] in url for url in sources)  # the evidence table's row
    assert set(L.SPEECHES) | set(L.TURNS) == set(L.ORDER) and len(L.ORDER) == 12  # fmt: skip


def test_the_script_key_is_the_seat_and_the_stage_of_a_turn():
    def text(seat: str, stage: str) -> str:
        return f"## Claim ledger\nYou are seat {seat}. Your claims: none yet.\n{stage}\n"

    assert [L._key(text("C", stage)) for stage in (OPENING, REBUTTAL, CLOSING)] == [
        "C:opening", "C:rebuttal", "C:closing"]  # fmt: skip
    assert L._key("A note from the HTTP API") is None  # no seat and stage: no speech
    with pytest.raises(KeyError):
        L.scripted(L.SPEECHES, text("E", OPENING))  # never a default speech
    assert L.scripted(L.SPEECHES, a2a.PROBE_TEXT) == "The remote debater is here."  # agents.check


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
    debate = {"id": "00000000-0000-0000-0000-0000000000dd", "topic": L.TOPIC, "language": "en",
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


#: How a section is emptied, by the name the summary counts it under.
EMPTIED = {
    "claims": lambda doc: doc.update(
        agreed=[], contested=[], unanswered_attacks=[], unexamined=[], conceded=[]
    ),
    "evidence": lambda doc: doc.update(evidence=[]),
    "concessions": lambda doc: doc.update(conceded=[]),
    "open_questions": lambda doc: doc.update(open_questions=[]),
    "blind_spots": lambda doc: doc.update(blind_spots=[]),
}


@pytest.mark.parametrize("section", EMPTIED)
def test_an_empty_section_fails_the_result_clause(section):
    doc = document()
    EMPTIED[section](doc)
    assert L.sections(doc)[section] == 0 and L.document_holds(L.sections(doc)) is False
    facts = good(NOT_LOGGED_IN) | {"result": L.sections(doc)}
    assert L.evaluate(facts)["clauses"]["result_document"] is False


def test_a_document_of_another_schema_fails_the_result_clause():
    for schema in ("debate-result/2", None, "debate-record/1"):
        doc = document() | {"schema": schema}
        assert L.document_holds(L.sections(doc)) is False, schema
        assert L.evaluate(good(LOGGED_IN) | {"result": L.sections(doc)})["clauses"][
            "result_document"] is False  # fmt: skip
    assert L.document_holds({}) is False  # no document at all


# The clauses.


def browser(member: str, obj: int) -> dict:
    """What one run keeps of a browser: the member, the browser object, and that it followed."""
    return {"member": member, "browser": obj, "contexts": 1, "viewport": L.SCREEN, "before": 0,
            "seen": 12, "order": True, "ended": True}  # fmt: skip


def good(probe: dict) -> dict:
    """The facts of a run in which everything held, for the ``probe`` the product gave."""
    seats = {role: f"seat-{role}" for role in ROLES}
    # fmt: off
    return L.blank(probe) | {
        "seats": seats,
        "speeches": {"accepted": 12, "failed": 0, "seqs": list(range(19, 73)),
                     "by_seat": {seats[role]: 3 for role in ("local", "connected", "a2a", "human")}},
        "human": {"speeches": 3, "answers": 1, "moves": 2},
        "browsers": [browser("member-a", 1), browser("member-b", 2)],
        "connected": {"separate": True, "url_env": True, "mode": "600",
                      "turns": ["t1", "t2", "t3"], "speeches": ["t3", "t1", "t2"]},
        "a2a": {"healthy": True, "sends": 4, "contexts": ["d:cy"]},
        "result": L.sections(document()),
        "recall": {"published": "inv-1", "event": {"status": "recalled",
                                                    "investigations": [{"id": "inv-1", "title": "T"}]}},
        "faces": {face: {step: {"ok": True} for step in steps} for face, steps in L.STEPS.items()},
    }
    # fmt: on


def filled(tmp_path: Path, probe: dict) -> dict:
    """``good`` with every file the bundle keeps, written."""
    for files in L.FILES.values():
        for name in files:
            (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / name).touch()
    return good(probe) | {"bundle": str(tmp_path)}


def test_a_good_bundle_makes_every_clause_true(tmp_path):
    summary = L.evaluate(filled(tmp_path, LOGGED_IN))
    assert len(summary["clauses"]) == 9 and set(summary["clauses"].values()) == {True}
    assert summary["ok"] and summary["skipped"] == {} and L.exit_code(summary) == 0
    assert summary["evidence"] == {name: list(files) for name, files in L.FILES.items()}
    assert set(summary["evidence"]) == set(summary["clauses"])
    assert summary["seat_providers"] == {"local": "claude_code", "connected": "claude_code",
                                         "a2a": "scripted", "judge": "claude_code"}  # fmt: skip
    assert summary["a2a_seat"] == "scripted" and summary["result"] == L.sections(document())
    assert not [line for line in summary["not_proven"] if "local Claude Code seat" in line]


def test_two_browsers_is_false_unless_two_members_follow_the_whole_debate():
    def both_one_member(facts):
        facts["browsers"][1]["member"] = facts["browsers"][0]["member"]

    def one_browser_object(facts):
        facts["browsers"][1]["browser"] = facts["browsers"][0]["browser"]

    breaks = [
        both_one_member,
        one_browser_object,
        lambda facts: facts["browsers"].pop(),  # one browser
        lambda facts: facts["browsers"][1].update(contexts=2),  # two contexts in one browser
        lambda facts: facts["browsers"][1].update(viewport="1280x720"),
        lambda facts: facts["browsers"][0].update(before=1),  # in after the first speech
        lambda facts: facts["browsers"][0].update(seen=11),  # a speech it never showed
        lambda facts: facts["browsers"][1].update(order=False),  # another order
        lambda facts: facts["browsers"][0].update(ended=False),  # gone before the end
        lambda facts: facts.update(human={"speeches": 0}),  # nobody wrote from the turn form
        lambda facts: facts.update(human={"speeches": 3, "answers": 0, "moves": 2}),  # no duty
    ]
    for break_it in breaks:
        facts = good(NOT_LOGGED_IN)
        break_it(facts)
        assert L.evaluate(facts)["clauses"]["two_browsers"] is False
    # Logged in, the duties are the model's to put: a speech from the form is enough.
    facts = good(LOGGED_IN) | {"human": {"speeches": 3, "answers": 0, "moves": 0}}
    assert L.evaluate(facts)["clauses"]["two_browsers"] is True


def test_a_seat_that_never_spoke_fails_its_clause_and_so_does_a_failed_speech():
    def clauses(role: str, **changes) -> dict:
        facts = good(NOT_LOGGED_IN)
        facts["speeches"]["by_seat"][facts["seats"][role]] = changes.pop("spoken", 3)
        facts.get(role, {}).update(changes)
        return L.evaluate(facts)["clauses"]

    own = {"connected": "connected_seat_second_process", "a2a": "remote_a2a_seat"}
    for role, clause in own.items():
        assert [name for name, ok in clauses(role, spoken=0).items() if not ok] == [
            "local_claude_code_seat", clause]  # fmt: skip
    # The second process took other turns than the ones accepted; its token file was readable,
    # it was not a process of its own, or the address did not come by the variable.
    for changes in (
        {"turns": ["t1", "t2"]},
        {"separate": False},
        {"url_env": False},
        {"mode": "640"},
    ):
        assert clauses("connected", **changes)["connected_seat_second_process"] is False
    assert clauses("connected", mode=0o600)["connected_seat_second_process"] is False  # a number
    assert clauses("connected", turns=["t2", "t3", "t1"])["connected_seat_second_process"] is True
    # The agent is not healthy, or the server was sent nothing, fewer turns than it spoke, or
    # no turn of this debate's.
    for changes in ({"healthy": False}, {"sends": 0}, {"sends": 2}, {"contexts": []}):
        assert clauses("a2a", **changes)["remote_a2a_seat"] is False
    # Any seat's speech failed: no seat is heard.
    for probe, names in (
        (NOT_LOGGED_IN, tuple(own.values())),
        (LOGGED_IN, ("local_claude_code_seat",)),
    ):
        facts = good(probe)
        facts["speeches"]["failed"] = 1
        assert not any(L.evaluate(facts)["clauses"][name] for name in names)


def test_a_missing_recall_fails_the_second_debate():
    breaks = [
        lambda recall: recall.update(event=None),  # no memory.recalled event
        lambda recall: recall.update(event={"status": "none", "investigations": []}),
        lambda recall: recall.update(event={"investigations": [{"id": "inv-9", "title": "other"}]}),
        lambda recall: recall.update(published=None),  # nothing was published
    ]
    for break_it in breaks:
        facts = good(LOGGED_IN)
        break_it(facts["recall"])
        summary = L.evaluate(facts)
        assert summary["clauses"]["second_debate_recalls"] is False and L.exit_code(summary) == 1
    assert L.evaluate(good(LOGGED_IN))["clauses"]["second_debate_recalls"] is True


def test_a_face_is_true_only_when_every_step_of_it_held():
    for face, steps in L.STEPS.items():
        for step in steps:
            facts = good(LOGGED_IN)
            faces = facts["faces"][face]
            faces[step]["ok"] = False
            assert L.evaluate(facts)["clauses"][face] is False, (face, step)
            del faces[step]  # a step never taken is not a pass
            assert L.evaluate(facts)["clauses"][face] is False, (face, step)
    facts = good(LOGGED_IN)
    facts["faces"]["cli"]["pause"]["ok"] = "true"  # not the boolean the run writes
    assert L.evaluate(facts)["clauses"]["cli"] is False
    assert L.STEPS["http_api"] == ("create", "stream", "intervention", "pause", "resume", "result")
    assert "read_back" in L.STEPS["cli"] and "http_face" in L.STEPS["mcp"]


# The local Claude Code seat and the exit.


def test_the_local_claude_code_seat_is_never_true_without_the_login():
    assert L.evaluate(good(LOGGED_IN))["clauses"]["local_claude_code_seat"] is True
    seated = [(NOT_LOGGED_IN, "scripted"), (NOT_LOGGED_IN, "claude_code"), (LOGGED_IN, "scripted")]
    odd = ({}, {"ready": "yes", "reason": ""}, None)  # no answer, or not a boolean
    for probe, provider in [*seated, *[(one, "claude_code") for one in odd]]:
        facts = good(NOT_LOGGED_IN) | {"probe": probe}
        facts["seat_providers"]["local"] = provider  # whatever the run says it seated
        assert L.evaluate(facts)["clauses"]["local_claude_code_seat"] is False, (probe, provider)
    facts = good(LOGGED_IN)  # logged in, the CLI seated, and Ada never spoke
    facts["speeches"]["by_seat"][facts["seats"]["local"]] = 0
    assert L.evaluate(facts)["clauses"]["local_claude_code_seat"] is False


def test_the_exit_is_3_only_when_the_missing_login_left_the_local_seat_out(tmp_path):
    summary = L.evaluate(filled(tmp_path, NOT_LOGGED_IN))
    assert [clause for clause, ok in summary["clauses"].items() if ok is False] == [L.LOGIN]
    assert list(summary["skipped"]) == [L.LOGIN]
    assert summary["skipped"][L.LOGIN] == f"{L.KEY}: {NOT_LOGGED_IN['reason']}"
    assert summary["ok"] is False and L.exit_code(summary) == 3
    assert summary["seat_providers"]["local"] == "scripted"
    assert [line for line in summary["not_proven"] if L.KEY in line]  # the run says what it hid
    # Not logged in, and another clause false too: this host could have proven that one.
    breaks = [
        lambda facts: facts["a2a"].update(healthy=False),
        lambda facts: facts["faces"]["cli"].pop("watch"),
        lambda facts: facts["browsers"][0].update(ended=False),
        lambda facts: facts["result"].update(blind_spots=0),
        lambda facts: facts["recall"].update(event=None),
        lambda facts: facts["connected"].update(mode="644"),
        lambda facts: facts["faces"]["mcp"]["pause"].update(ok=False),
    ]
    for break_it in breaks:
        facts = good(NOT_LOGGED_IN)
        break_it(facts)
        assert L.exit_code(L.evaluate(facts)) == 1
    # Logged in: nothing skipped and all true is 0; anything false is 1.
    assert L.exit_code(L.evaluate(filled(tmp_path, LOGGED_IN))) == 0
    facts = good(LOGGED_IN)
    del facts["faces"]["mcp"]["http_face"]
    assert L.exit_code(L.evaluate(facts)) == 1
    # Logged in, and a clause skipped all the same: 1, never 3.
    summary = L.evaluate(filled(tmp_path, LOGGED_IN))
    summary["skipped"] = {L.LOGIN: "SKIPPED: CLAUDE_CODE_OAUTH_TOKEN: ..."}
    assert L.exit_code(summary) == 1
    # The run broke after every fact was in: still 1, never a pass.
    for probe in (NOT_LOGGED_IN, LOGGED_IN):
        summary = L.evaluate(filled(tmp_path, probe) | {"error": "the run broke"})  # fmt: skip
        assert L.exit_code(summary) == 1 and summary["ok"] is False


# What the events say, the redactor and the bundle.


def test_what_the_stored_events_say_about_who_took_part():
    seats = {role: f"{role}-id" for role in ROLES}

    def event(seq, kind, role, **payload):
        return {"seq": seq, "type": kind, "seat_id": seats.get(role), "payload": payload}

    facts = L.blank(NOT_LOGGED_IN) | {"seats": seats, "connected": {"separate": True}}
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
    sends = [{"message": {"contextId": "d:a2a-id", "messageId": "t2"}}, {"message": {"contextId": "probe", "messageId": "p1"}}]  # the check's own turn
    # fmt: on
    L.took_part(facts, "d", items, log, sends, {"status": "healthy"})
    assert facts["speeches"] == {"accepted": 4, "failed": 1, "seqs": [19, 20, 23, 24],
                                 "by_seat": {"local-id": 1, "a2a-id": 1, "human-id": 2}}  # fmt: skip
    assert facts["human"] == {"speeches": 2, "answers": 1, "moves": 1}
    assert faces["cli"]["intervention"]["ok"] is True  # handed to a speaker
    assert faces["mcp"]["intervention"]["ok"] is False  # posted, never handed on
    assert facts["connected"] == {"separate": True, "turns": [TURN], "speeches": []}  # it failed
    assert facts["a2a"] == {"sdk": facts["a2a"]["sdk"], "binding": "HTTP+JSON 1.0 on loopback",
                            "healthy": True, "sends": 1, "contexts": ["d:a2a-id"],
                            "message_ids": ["t2"]}  # fmt: skip
    assert facts["a2a"]["sdk"]  # the official SDK's own version


def test_a_missing_tool_is_named(monkeypatch):
    monkeypatch.setattr(L.shutil, "which", lambda name: None)
    assert L.missing_tools() == ["the claude executable on PATH"]  # the rest is installed here
    monkeypatch.setattr(L.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setitem(sys.modules, "a2a", None)  # an SDK that cannot be imported
    assert L.missing_tools() == ["the a2a-sdk (pip install 'a2a-sdk[http-server]')"]


def test_the_redactor_hides_secrets_and_places(monkeypatch, tmp_path):
    monkeypatch.setenv("AD_DSN", "postgresql://ad_app:throwaway@127.0.0.1:5432/am")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    redactor = L.Redactor()
    text = redactor.text(
        f"at {tmp_path / 'home' / 'x'} in {L.ROOT} with {am_root()} on "
        f"{socket.gethostname()}: postgresql://ad_app:throwaway@127.0.0.1:5432/am"
    )
    for gone in ("throwaway", str(tmp_path), str(L.ROOT), str(am_root()), socket.gethostname()):
        assert gone not in text, gone
    assert text == ("at <home>/x in <agents_debate checkout> with <agents_memory checkout> on "
                    "<host>: <token>")  # fmt: skip
    assert redactor.text("nothing to hide") == "nothing to hide"
    redactor.add(
        "", "sk_ad_seat_abc123def456"
    )  # a seat token minted later; an empty value is nothing
    assert redactor.json({"token": "sk_ad_seat_abc123def456"}) == '{\n "token": "<token>"\n}'
    kept = tmp_path / "bundle"
    kept.mkdir()
    (kept / "seat.log").write_text("the seat process: sk_ad_seat_abc123def456\n")
    (kept / "shots").mkdir()
    (kept / "shots" / "a.png").write_bytes(b"\x89PNG" + b"sk_ad_seat_abc123def456")  # never read
    assert redactor.leaks(kept) == ["seat.log"]
    (kept / "seat.log").write_text(redactor.text("the seat process: sk_ad_seat_abc123def456"))
    assert redactor.leaks(kept) == []


def test_the_bundle_goes_outside_the_checkout(tmp_path, monkeypatch):
    monkeypatch.setenv("AD_LIVE_PROOF_OUT", str(tmp_path / "bundle"))
    assert L.bundle_dir() == tmp_path / "bundle" and (tmp_path / "bundle").is_dir()
    monkeypatch.setenv("AD_LIVE_PROOF_OUT", str(L.ROOT / "where-it-was-called"))
    with pytest.raises(SystemExit):
        L.bundle_dir()
    assert not (L.ROOT / "where-it-was-called").exists()


def test_the_scripted_a2a_server_answers_the_product_client(monkeypatch):
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    with L.remote(L.SPEECHES) as server:  # the tests' server on the official SDK, on loopback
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
