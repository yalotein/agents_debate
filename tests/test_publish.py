"""Debate Record v1: what ``memory.publish`` writes for a result document (plan row 8.3).

Design 12 sections 9.3 to 9.5: one call per item in the ledger's final state, with the label
recall reads back, real status and stance, a fixed idempotency key each, and nothing a person
wrote (a human seat's claims and questions, the room's questions, a verdict that may quote them)
unless the host ticks ``human_text``. Pure: the document is built by ``protocol/result.build``
from stored-row shapes; the calls on real services are in ``service/test_publish_live.py``.
"""

from datetime import UTC, datetime

import pytest

from agents_debate.engine.judge import no_synthesis
from agents_debate.errors import ApiError
from agents_debate.identity import Platform
from agents_debate.protocol.result import Publication, build
from agents_debate.service.context import Ctx
from agents_debate.service.publish import INCLUDE, PublishRequest, counts, publish, record
from agents_debate.service.recall import carried

A, B, H, J = (f"00000000-0000-0000-0000-00000000000{n}" for n in range(1, 5))
D = "00000000-0000-0000-0000-0000000000dd"
SEATS = [
    {"id": A, "name": "Lin", "stance": "support", "kind": "claude_code"},
    {"id": B, "name": "Omar", "stance": "oppose", "kind": "claude_code"},
    {"id": H, "name": "Hana", "stance": "neutral", "kind": "human"},
    {"id": J, "name": "Judy", "stance": "judge", "kind": "claude_code"},
]
VERDICT = {**no_synthesis("x"), "method": "judge_seat", "text": "Hana said so.",
           "recommendation": "Run a pilot.", "confidence": 0.6, "decided": True, "reason": None}  # fmt: skip


def src(url, title=""):
    return {"url": url, "title": title, "cited": True, "reachable": True, "grounded": None}


def reply(seat, round_, move, text, evidence=()):
    return {"seat_id": seat, "round": round_, "move": move, "text": text,
            "evidence": list(evidence), "answered_round": None, "withdrawn_round": None}  # fmt: skip


def claim(label, seat, status, text, evidence=(), replies=()):
    return {"label": label, "seat_id": seat, "round": 1, "text": text, "evidence": list(evidence),
            "status": status, "replies": list(replies)}  # fmt: skip


def question(label, seat, text):
    return {"label": label, "seat_id": seat, "to_seat_id": A, "claim": None, "round": 2,
            "text": text, "status": "unanswered"}  # fmt: skip


LEDGER = {
    "claims": [
        claim("A1", A, "agreed", "Sick leave fell\nin the pilot.", [src("https://p.example/r", "R")],
              [reply(B, 2, "concede", "True.")]),
        claim("B1", B, "conceded", "Output always falls.",
              replies=[reply(A, 2, "rebut", "Output held."), reply(B, 3, "concede", "Fair.")]),
        claim("A2", A, "contested", "Morale rose.",
              replies=[reply(B, 2, "rebut", "Self-reported.", [src("https://q.example/s")])]),
        claim("C1", H, "contested", "My team hated it.", [src("https://h.example/blog")],
              [reply(B, 2, "rebut", "One team.")]),
        claim("A3", A, "open", "Costs are flat."),
    ],
    "questions": [question("Q1", B, "What about shifts?"), question("Q2", None, "Who pays?"),
                  question("Q3", H, "Can I opt out?")],
    "blind_spots": [
        {"source": "unanswered_question", "text": "What about shifts?", "basis": ["Q1"]},
        {"source": "unanswered_question", "text": "Who pays?", "basis": ["Q2"]},
        {"source": "unexamined_claim", "text": "Costs are flat.", "basis": ["A3"]},
        {"source": "judge_note", "text": "Nobody asked Hana's team twice.", "basis": []},
        {"source": "room_flag", "text": "My manager Bob is lying.", "basis": []},
    ],
}  # fmt: skip


def document(seats=SEATS, synthesis=VERDICT, language="en", ledger=LEDGER):
    debate = {"id": D, "topic": "A four-day week?", "language": language, "status": "completed",
              "status_reason": "max_rounds", "rounds": 3, "config": {}}  # fmt: skip
    return build(debate, seats, ["opening"], [], ledger, synthesis, (1, 9))


#: The reason of a concession as memory.publish writes it, in the debate's language (I-067): with
#: the rebuttal that caused it quoted; with that rebuttal left out (a person wrote it); with no
#: cause at all. The memory contract's format (design 12 section 9.6).
REASONS = {
    "en": ("conceded by Omar in round 3 after Lin: Output held.",
           "conceded by Omar in round 3 after Lin.", "conceded by Omar in round 3"),
    "zh": ("Omar 在第 3 轮因 Lin 的反驳让步：Output held.", "Omar 在第 3 轮因 Lin 的反驳让步。",
           "Omar 在第 3 轮让步"),
}  # fmt: skip


def by_key(calls):
    keyed = {a["idempotency_key"].removeprefix(f"ad:{D}:"): (tool, a) for tool, a in calls}
    assert len(keyed) == len(calls)  # one fixed key per call
    return keyed


def test_each_item_is_one_call_in_its_final_state_with_the_label_recall_reads():
    calls = record(document(), INCLUDE)
    assert calls[0] == ("start_investigation",
                        {"title": "A four-day week?", "idempotency_key": f"ad:{D}:start"})  # fmt: skip
    keyed = by_key(calls)
    assert sorted(keyed) == sorted([
        "start", "claim:A1", "claim:A2", "conceded:B1", "question:Q1", "blind_spot:1",
        "blind_spot:3", "source:A1:support:S1", "source:A2:contradict:S2"])  # fmt: skip
    tool, a1 = keyed["claim:A1"]
    assert (tool, a1["status"]) == ("record_finding", "decided")
    assert a1["summary"] == "[A1 agreed] Lin (support): Sick leave fell in the pilot."
    assert a1["detail"] == {
        "schema": "debate/1", "debate_id": D, "language": "en", "kind": "claim", "label": "A1",
        "seat": "Lin", "stance": "support", "round": 1, "claim_state": "agreed",
        "relation": [{"by": "Omar", "round": 2, "move": "concede"}]}  # fmt: skip
    assert keyed["claim:A2"][1]["status"] == "open"
    assert keyed["claim:A2"][1]["summary"].startswith("[A2 contested] Lin (support): ")
    tool, b1 = keyed["conceded:B1"]
    assert (
        tool == "record_ruled_out" and b1["direction"] == "[B1] Omar (oppose): Output always falls."
    )
    assert b1["reason"] == REASONS["en"][0]
    q1 = keyed["question:Q1"][1]
    assert (q1["status"], q1["summary"]) == (
        "open",
        "[Q1 unanswered question] Omar: What about shifts?",
    )
    assert keyed["blind_spot:3"][1]["summary"] == "[blind spot: unexamined_claim] Costs are flat."
    tool, s1 = keyed["source:A1:support:S1"]
    assert (tool, s1["stance"], s1["claim"], s1["source_ref"], s1["source_title"]) == (
        "record_claim_provenance", "support", "Sick leave fell in the pilot.",
        "https://p.example/r", "R")  # fmt: skip
    assert s1["source_metadata"]["cited_by"] == ["Lin"]
    assert keyed["source:A2:contradict:S2"][1]["stance"] == "contradict"
    assert counts(calls).model_dump() == {"findings": 5, "open": 4, "ruled_out": 1, "sources": 2}


def test_a_persons_text_and_a_verdict_that_may_quote_it_need_the_tick():
    text = str(record(document(), INCLUDE))
    for withheld in ("My team hated it", "Who pays", "Can I opt out", "h.example", "Run a pilot",
                     "Nobody asked"):  # fmt: skip
        assert withheld not in text
    ticked = by_key(record(document(), [*INCLUDE, "human_text"]))
    assert ticked["claim:C1"][1]["summary"] == "[C1 contested] Hana (neutral): My team hated it."
    assert ticked["question:Q2"][1]["summary"] == "[Q2 unanswered question] room: Who pays?"
    assert {"question:Q3", "blind_spot:2", "blind_spot:4", "source:C1:support:S3"} <= set(ticked)
    tool, verdict = ticked["verdict"]
    assert (verdict["status"], verdict["summary"]) == (
        "decided",
        "[verdict, judge seat] Run a pilot.",
    )
    assert verdict["detail"]["text"] == "Hana said so."


def test_a_rebuttal_by_a_person_is_named_but_not_quoted_in_a_concession():
    seats = [{**s, "kind": "human"} if s["id"] == A else s for s in SEATS]
    keyed = by_key(record(document(seats), INCLUDE))
    assert keyed["conceded:B1"][1]["reason"] == REASONS["en"][1]
    assert not any(k.startswith("claim:A") for k in keyed)
    assert "blind_spot:3" not in keyed  # it repeats the person's unexamined claim A3


@pytest.mark.parametrize("language", ["en", "zh"])
def test_the_reason_of_a_concession_is_written_in_the_debates_language(language):
    """I-067: a stored document is in the debate language (design 40 section 2), and so is the
    reason written to memory for a concession: what was English for every debate is now Chinese
    for a Chinese one. The room shows a recalled line's reason as it comes."""
    quoted, withheld, uncaused = REASONS[language]
    by_person = [{**s, "kind": "human"} if s["id"] == A else s for s in SEATS]
    uncaused_ledger = {**LEDGER, "claims": [
        {**c, "replies": [r for r in c["replies"] if r["move"] == "concede"]}
        if c["label"] == "B1" else c for c in LEDGER["claims"]
    ]}  # fmt: skip
    reason = lambda doc: by_key(record(doc, INCLUDE))["conceded:B1"][1]["reason"]  # noqa: E731
    assert reason(document(language=language)) == quoted
    assert reason(document(by_person, language=language)) == withheld
    assert reason(document(language=language, ledger=uncaused_ledger)) == uncaused


def test_only_a_decided_synthesis_is_a_verdict_and_include_filters():
    no_human = [s for s in SEATS if s["kind"] != "human"]
    assert "verdict" in by_key(record(document(no_human), INCLUDE))
    for synthesis in (no_synthesis("JUDGE_FAILED"), {**VERDICT, "decided": False}):
        assert "verdict" not in by_key(record(document(no_human, synthesis), INCLUDE))
    assert sorted(by_key(record(document(), ["agreed"]))) == ["claim:A1", "start"]
    assert sorted(by_key(record(document(), ["agreed", "evidence"]))) == [
        "claim:A1", "source:A1:support:S1", "start"]  # fmt: skip


def test_a_room_flag_is_a_persons_words_and_needs_the_tick():
    """W8-02: the room's flag becomes a blind spot with no basis, but a person wrote it."""
    assert "Bob" not in str(record(document(), INCLUDE))
    ticked = by_key(record(document(), [*INCLUDE, "human_text"]))
    assert (
        ticked["blind_spot:5"][1]["summary"] == "[blind spot: room_flag] My manager Bob is lying."
    )


def test_human_text_alone_names_no_group_and_is_refused_before_anything_is_written():
    """W8-05: it would publish an empty record and store it as final."""
    ctx = Ctx(None, "en", "r", Platform("http://127.0.0.1:9"), "team_x", bearer="sk_am_throwaway")
    for include in (["human_text"], []):
        with pytest.raises(ApiError) as refused:
            publish(ctx, PublishRequest(debate_id=D, include=include))
        assert refused.value.code == "VALIDATION_ERROR"


def published(doc, include):
    when = datetime(2026, 11, 22, tzinfo=UTC)
    publication = Publication(investigation_id=D, by="u", at=when, include=sorted(include),
                              counts=counts(record(doc, include)))  # fmt: skip
    return doc.model_copy(
        update={"memory": doc.memory.model_copy(update={"published": publication})}
    )


def test_an_open_claim_another_seat_examined_is_an_open_finding_and_an_unexamined_one_a_blind_spot():
    """R2 lenses:ADENG-21: a claim that ends open after another seat replied to it (ruling F52
    writes no blind spot for an examined claim) was written to memory in no form, so no recalled
    line and no carried item of a follow-up held it. It is an open finding, labelled as recall
    and carried already read; its unexamined twin stays with its blind spot alone."""
    ledger = {
        **LEDGER,
        "claims": [
            *LEDGER["claims"],
            claim(
                "B2",
                B,
                "open",
                "Breaks cost more.",
                [src("https://b.example/x", "X")],
                [reply(A, 2, "clarify", "Which breaks?")],
            ),
            claim("C2", H, "open", "My commute got worse.", replies=[reply(B, 2, "rebut", "One.")]),
        ],
    }
    doc = document(ledger=ledger)

    keyed = by_key(record(doc, INCLUDE))

    tool, b2 = keyed["claim:B2"]
    assert (tool, b2["status"], b2["summary"]) == (
        "record_finding",
        "open",
        "[B2 open] Omar (oppose): Breaks cost more.",
    )
    assert b2["detail"]["claim_state"] == "open"
    assert b2["detail"]["relation"] == [{"by": "Lin", "round": 2, "move": "clarify"}]
    source = next(k for k in keyed if k.startswith("source:B2:"))  # its source is provenance
    assert keyed[source][1]["stance"] == "support"
    assert "claim:A3" not in keyed  # the unexamined twin: its blind spot alone, as before
    assert keyed["blind_spot:3"][1]["summary"] == "[blind spot: unexamined_claim] Costs are flat."
    assert "claim:C2" not in keyed  # a person's words: the tick alone adds them
    ticked = by_key(record(doc, [*INCLUDE, "human_text"]))
    assert ticked["claim:C2"][1]["summary"] == "[C2 open] Hana (neutral): My commute got worse."
    assert "claim:B2" not in by_key(record(doc, ["agreed"]))  # written with the contested group
    assert by_key(record(doc, ["contested"]))["claim:B2"][0] == "record_finding"

    carried_open = [i for i in carried(published(doc, INCLUDE)) if i["label"] in ("A3", "B2")]
    assert carried_open == [
        {
            "from_debate_id": D,
            "label": "B2",
            "state": "open",
            "text": "Omar (oppose): Breaks cost more.",
        }
    ]


def test_the_label_ties_a_source_to_its_open_claim_whatever_the_seat_s_name_and_the_words():
    """R2 lenses:AMMEM-2, CRITIC-5, the agents_debate half (the round trip on real services is
    ``contract/test_memory_front_door.py``). AM gives a source to one finding: the one with the
    label AD writes into the finding and into the source. Here a blind spot repeats the claim's
    text under a line with fewer words, and the seat's name holds two words, so on the texts alone
    the source would go to the blind spot: the label, in both places, keeps it under the claim."""
    seats = [{**SEATS[0], "name": "Nadia Haddad"}, *SEATS[1:]]
    text = "Shift sick leave needs a monthly check."
    ledger = {
        "claims": [
            claim("A1", A, "open", text, [src("https://a.example/rota", "Rota log")],
                  [reply(B, 2, "rebut", "Too few teams.")]),
            claim("B2", B, "open", text),  # never examined: written as its blind spot alone
        ],
        "questions": [],
        "blind_spots": [{"source": "unexamined_claim", "text": text, "basis": ["B2"]}],
    }  # fmt: skip
    keyed = by_key(record(document(seats=seats, ledger=ledger), INCLUDE))

    tool, finding = keyed["claim:A1"]
    assert (tool, finding["summary"], finding["status"]) == (
        "record_finding", "[A1 open] Nadia Haddad (support): Shift sick leave needs a monthly check.", "open",
    )  # fmt: skip
    assert (finding["detail"]["kind"], finding["detail"]["label"], finding["detail"]["seat"]) == (
        "claim", "A1", "Nadia Haddad",
    )  # fmt: skip
    (source,) = [arguments for key, (_, arguments) in keyed.items() if key.startswith("source:A1:")]
    assert (source["claim"], source["stance"], source["source_metadata"]["label"]) == (
        text, "support", "A1",
    )  # fmt: skip
    assert "claim:B2" not in keyed
    spot = keyed["blind_spot:1"][1]
    assert (spot["summary"], spot["detail"]["kind"], "label" in spot["detail"]) == (
        "[blind spot: unexamined_claim] Shift sick leave needs a monthly check.", "blind_spot", False,
    )  # fmt: skip


def test_a_follow_up_carries_exactly_the_open_claims_and_questions_its_parent_published():
    """W8-04: from the publication, not AM's still_open (remarks added, supported ones left out)."""
    assert carried(document()) == []  # never published: nothing to carry
    assert carried(published(document(), INCLUDE)) == [
        {"from_debate_id": D, "label": "A2", "state": "contested",
         "text": "Lin (support): Morale rose."},
        {"from_debate_id": D, "label": "Q1", "state": "unanswered", "text": "Omar: What about shifts?"},
    ]  # fmt: skip
    ticked = carried(published(document(), [*INCLUDE, "human_text"]))
    assert [item["label"] for item in ticked] == ["A2", "C1", "Q1", "Q2", "Q3"]
    assert carried(published(document(), ["agreed"])) == []
