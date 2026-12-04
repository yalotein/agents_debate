"""The result document ``debate-result/1`` (design 11 section 8, row 7.5), computed in code.

From stored rows in the shape ``ledger.get`` returns: the five claim-map lists, concessions with
their cause, open questions, blind spots, dissent, the evidence table with one row per URL, each
seat's last parsed footer as its position, the method counts, and the markdown. The document's
JSON schema is the golden file ``tests/golden/debate-result-1.schema.json``: a change of
contract is a diff a reviewer sees; rewrite it only with ``AD_WRITE_GOLDEN=1``.
"""

import json
import os
from pathlib import Path

from agents_debate.engine.judge import no_synthesis
from agents_debate.i18n import catalogue
from agents_debate.protocol.result import Document, build, url_text
from agents_debate.protocol.result_markdown import markdown

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "debate-result-1.schema.json"
A, B, C, J = (f"00000000-0000-0000-0000-00000000000{n}" for n in range(1, 5))
SEATS: list[dict] = [  # in position order, as ``build`` takes them
    {"id": A, "name": "Ada", "stance": "support", "kind": "claude_code", "speeches": 2},
    {"id": B, "name": "Bo", "stance": "oppose", "kind": "connected", "speeches": 1},
    {"id": C, "name": "Cy", "stance": "neutral", "kind": "a2a", "speeches": 1, "failures": 1},
    {"id": J, "name": "Judy", "stance": "judge", "kind": "claude_code", "model": "haiku"},
]


def source(url, reachable=None, grounded=None, contradicted=False):
    return {"url": url, "title": "", "cited": True, "reachable": reachable, "grounded": grounded,
            "contradicted": contradicted}  # fmt: skip


def reply(seat, round_, move, text, evidence=(), withdrawn=None):
    return {"seat_id": seat, "round": round_, "move": move, "text": text,
            "evidence": list(evidence), "answered_round": None, "withdrawn_round": withdrawn}  # fmt: skip


def claim(label, seat, status, text, evidence=(), replies=()):
    return {"label": label, "seat_id": seat, "round": 1, "text": text, "evidence": list(evidence),
            "status": status, "replies": list(replies)}  # fmt: skip


LEDGER = {
    "claims": [
        claim("A1", A, "unanswered", "CI | time\nhalves.",
              [source("https://a.example/x", True, contradicted=True)],
              [reply(B, 2, "rebut", "Only unit tests.", [source("https://b.example/y", False)])]),
        claim("A2", A, "conceded", "Flakes vanish.",
              replies=[reply(C, 1, "rebut", "They move."), reply(A, 2, "concede", "Fair.")]),
        claim("B1", B, "agreed", "Speed costs.",
              replies=[reply(A, 2, "concede", "Yes."), reply(C, 2, "concede", "Yes.")]),
        claim("C1", C, "open", "Measure first.", [source("https://a.example/x/", None, True)]),
    ],
    "questions": [
        {"label": "Q1", "seat_id": C, "to_seat_id": B, "claim": "B1", "round": 2,
         "text": "Which suite?", "status": "unanswered"},
        {"label": "Q2", "seat_id": None, "to_seat_id": None, "claim": None, "round": 2,
         "text": "Cost?", "status": "answered"},
    ],
    "blind_spots": [
        {"source": "unanswered_attack", "text": "CI time halves.", "basis": ["A1"]},
        {"source": "unanswered_question", "text": "Which suite?", "basis": ["Q1"]},
        {"source": "unexamined_claim", "text": "Measure first.", "basis": ["C1"]},
    ],
}  # fmt: skip
SPEECHES = [
    {"seat_id": A, "round": 1, "ledger_parse": "ok", "ledger": {"misses": []},
     "footer": {"position": "Yes.", "confidence": 0.7, "claims": [], "replies": []}},
    {"seat_id": B, "round": 1, "ledger_parse": "ok",
     "footer": {"position": "No.", "claims": [], "replies": [], "would_change_my_mind": "Data"}},
    {"seat_id": C, "round": 1, "ledger_parse": "absent"},
    {"seat_id": A, "round": 2, "ledger_parse": "failed", "footer_code": "FOOTER_NOT_JSON",
     "ledger": {"misses": ["OBLIGATION_SKIPPED"]}},
]  # fmt: skip


def document(synthesis=None, language="en", ledger=LEDGER, **debate) -> Document:
    debate = {"id": "00000000-0000-0000-0000-0000000000dd", "topic": "Fast tests?",
              "language": language, "status": "completed", "status_reason": "max_rounds",
              "rounds": 3, "config": {"web_search": False}, **debate}  # fmt: skip
    return build(debate, SEATS, ["opening", "rebuttal", "closing"], SPEECHES, ledger,
                 synthesis or no_synthesis("JUDGE_FAILED"), (1, 40))  # fmt: skip


def test_the_claim_map_holds_one_list_per_final_state_with_concessions_and_their_cause():
    doc = document()
    lists = {name: [c.label for c in getattr(doc, name)]
             for name in ("agreed", "contested", "unanswered_attacks", "unexamined", "conceded")}  # fmt: skip
    assert lists == {"agreed": ["B1"], "contested": [], "unanswered_attacks": ["A1"],
                     "unexamined": ["C1"], "conceded": ["A2"]}  # fmt: skip
    (a2,) = doc.conceded
    assert a2.conceded_round == 2 and (a2.cause.by, a2.cause.round) == ("C", 1)
    assert [(r.by, r.move) for r in doc.unanswered_attacks[0].replies] == [("B", "rebut")]
    assert [(q.label, q.from_, q.to) for q in doc.open_questions] == [("Q1", "C", "B")]
    assert [s.source for s in doc.blind_spots] == [
        "unanswered_attack", "unanswered_question", "unexamined_claim"]  # fmt: skip


def test_positions_dissent_evidence_and_method_are_computed():
    doc = document()
    assert [(p.seat, p.position, p.confidence, p.would_change_my_mind) for p in doc.positions] == [
        ("A", "Yes.", 0.7, ""), ("B", "No.", None, "Data")]  # fmt: skip
    # B still rebuts A1, which did not end conceded; C's rebut was on a conceded claim.
    assert [(d.seat, d.position, d.holds, d.rejects) for d in doc.dissent] == [
        ("B", "No.", [], ["A1"])]  # fmt: skip
    s1, s2 = doc.evidence  # one row per URL; a trailing slash is the same URL
    assert (s1.id, s1.cited_by, s1.supports, s1.against) == ("S1", ["A", "C"], ["A1", "C1"], [])
    assert (s1.reachable, s1.grounded, s1.contradicted) == (True, True, True)
    assert (s2.id, s2.cited_by, s2.against, s2.reachable, s2.grounded) == (
        "S2", ["B"], ["A1"], False, None)  # fmt: skip
    assert doc.unanswered_attacks[0].evidence == ["S1"]
    m = doc.method
    assert m.footers == {"ok": 2, "absent": 1, "failed": 1}
    assert m.misses == {"OBLIGATION_SKIPPED": 1}
    assert m.stages == ["opening", "rebuttal", "closing", "judge"]  # the judge was asked
    assert (m.judge.kind, m.judge.model, m.web_search, m.early_stop) == (
        "claude_code", "haiku", False, False)  # fmt: skip
    assert [(s.letter, s.external, s.failures) for s in doc.seats] == [
        ("A", False, 0), ("B", False, 0), ("C", True, 1), (None, False, 0)]  # fmt: skip


def test_one_function_reads_each_seats_final_position_for_the_document_and_the_judge(monkeypatch):
    """I-104 (NEW-736): ``build`` from the stored rows and ``positions_text`` for the judge each
    computed each seat's last parsed footer, so a change to the rule had to be made twice. One
    function reads it (``last_footers``) and each of the two asks it once: A's round-1 footer
    stands over its round-2 speech that parsed none, in the document and in the judge's line."""
    from agents_debate.protocol import result

    read = getattr(result, "last_footers", None)
    assert read is not None, "no one function reads each seat's last parsed footer"
    asked = []

    def counted(speeches):
        asked.append(1)
        return read(speeches)

    monkeypatch.setattr(result, "last_footers", counted)
    assert [(p.seat, p.position, p.round) for p in document().positions] == [
        ("A", "Yes.", 1), ("B", "No.", 1)]  # fmt: skip
    assert len(asked) == 1  # the document asked for the reading once
    transcript = [  # the same four speeches as the transcript keeps them
        {"agent_name": name, "round_number": row["round"], "metadata": {"footer": row.get("footer")}}
        for name, row in zip(("Ada", "Bo", "Cy", "Ada"), SPEECHES)
    ]  # fmt: skip
    seats = {"Ada": {"letter": "A", "stance": "support"}, "Bo": {"letter": "B", "stance": "oppose"},
             "Cy": {"letter": "C", "stance": "neutral"}}  # fmt: skip
    assert result.positions_text(transcript, seats) == [
        "A support: Yes. (round 1, confidence 0.7)",
        "B oppose: No. (round 1) Would change its mind: Data",
        "C neutral: (no final position)",
    ]
    assert len(asked) == 2  # the judge's lines asked for the same reading, once more


def test_an_early_stop_is_reported_when_something_else_ended_the_closing_round():
    """W7-09: it was read from status_reason, so a deadline in the closing round hid it."""
    doc = document(status_reason="max_duration", early_stop=True)
    assert doc.method.early_stop is True


def test_the_stored_json_carries_the_schema_and_from_and_reads_back():
    doc = document()
    stored = json.loads(doc.model_dump_json())
    assert stored["schema"] == "debate-result/1"
    assert stored["open_questions"][0]["from"] == "C"
    assert stored["synthesis"]["method"] == "none" and stored["synthesis"]["decided"] is False
    assert Document.model_validate(stored) == doc


def test_an_evidence_address_is_written_as_the_address_and_nothing_more():
    """ADFIX-1: the evidence table wrote a seat's address as it was stored, so one holding a
    bracket pair and parentheses was a second link in a Markdown viewer. It is written
    percent-encoded now, as both exports write a source link's address."""
    address = "https://example.org/a)[Read](javascript:alert(1)"
    ledger = {**LEDGER, "claims": [claim("A1", A, "contested", "CI time.", [source(address)])]}
    assert url_text(address) == "https://example.org/a%29%5BRead%5D%28javascript:alert%281%29"

    text = markdown(document(ledger=ledger))

    (row,) = [line for line in text.splitlines() if "https://example.org/a" in line]
    assert f"| S1 | {url_text(address)} |" in row
    assert "[Read]" not in text and "[x](javascript" not in text


def test_the_markdown_has_every_section_and_agent_text_cannot_open_one():
    text = markdown(document())
    headings = [line for line in text.splitlines() if line.startswith("#")]
    assert headings == [
        "# Fast tests?", "## Verdict", "## Positions", "## Claim map", "### Agreed",
        "### Contested", "### Unanswered attacks", "### Open", "### Conceded",
        "## Concessions", "## Open questions", "## Blind spots", "### Unanswered attack",
        "### Unanswered question", "### Unexamined claim", "## Dissent", "## Evidence",
        "## Method",
    ]  # fmt: skip
    assert (
        "No synthesis was written. The sections below are computed from the claim ledger." in text
    )
    assert "| A1 | A | 1 | CI \\| time halves. | S1 | B rebut (R2): Only unit tests. |" in text
    assert "- Footers: 2 parsed, 1 broken, 1 missing" in text
    verdict = {**no_synthesis("x"), "method": "judge_seat", "text": "Fine.\n## Positions\nfake",
               "recommendation": "Ship it.", "confidence": 0.6, "decided": True, "reason": None}  # fmt: skip
    judged = markdown(document(verdict))
    assert "> ## Positions" in judged and judged.count("\n## Positions") == 1
    assert "Recommendation: Ship it." in judged and "Confidence: 60%" in judged


def test_a_zh_debate_gets_zh_headings():
    text = markdown(document(language="zh"))
    assert "## 裁决" in text and "### 未答辩的反驳" in text and "## 盲点" in text


PARENT = "11111111-1111-4111-8111-111111111111"
#: What a follow-up was given at its start, as ``memory.recalled`` holds it.
CARRIED = [
    {"from_debate_id": PARENT, "label": "A2", "state": "contested", "text": "Cy: They move."},
    {"from_debate_id": PARENT, "label": "B1", "state": "open", "text": "Bo: Speed costs."},
    {"from_debate_id": PARENT, "label": "Q1", "state": "unanswered", "text": "Cy: Which suite?"},
    {"from_debate_id": PARENT, "label": "Q2", "state": "unanswered", "text": "room: Cost?"},
    {"from_debate_id": PARENT, "label": "A9", "state": "contested", "text": "Ada: Never taken up."},
]  # fmt: skip


def test_a_carried_item_holds_how_the_statement_fared_in_the_follow_up():
    """I-039, K:WEB-4, K:SVC-2: each item a follow-up carried also holds how the follow-up's own
    claim or question of the same words ended, with its label there. Labels are the hub's, per
    debate, so this debate's item of the carried label is another statement unless its words are
    the same: its A2 says "Flakes vanish." where the carried A2 says "They move.", so that one was
    never taken up, like A9, whose label this debate has no item under. A statement is found by its
    words with the speaker publish wrote taken off, whitespace and case aside, under whichever
    label this debate gave it."""
    assert document().carried == []  # a debate that is no follow-up carries nothing
    doc = document(recalled={"carried": [*CARRIED,
        {"from_debate_id": PARENT, "label": "A7", "state": "open", "text": "Cy (a2a):  measure\nFIRST. "},
        {"from_debate_id": PARENT, "label": "Q7", "state": "unanswered", "text": "Bo:  which   SUITE?"},
    ]})  # fmt: skip
    assert [(c.label, c.state, c.own_state, c.own_label) for c in doc.carried] == [
        ("A2", "contested", "not_examined", None),  # this debate's A2 is "Flakes vanish."
        ("B1", "open", "agreed", "B1"),  # "Speed costs." under the same label
        ("Q1", "unanswered", "unanswered", "Q1"),
        ("Q2", "unanswered", "answered", "Q2"),
        ("A9", "contested", "not_examined", None),
        ("A7", "open", "open", "C1"),  # "Measure first.", this debate's C1
        ("Q7", "unanswered", "unanswered", "Q1"),  # "Which suite?", this debate's Q1
    ]  # fmt: skip
    stored = json.loads(doc.model_dump_json())
    assert [(item["own_state"], item["own_label"]) for item in stored["carried"]] == [
        ("not_examined", None), ("agreed", "B1"), ("unanswered", "Q1"), ("answered", "Q2"),
        ("not_examined", None), ("open", "C1"), ("unanswered", "Q1")]  # fmt: skip
    assert Document.model_validate(stored) == doc


def test_a_carried_item_is_found_by_its_words_though_the_speakers_name_holds_a_colon():
    """ADFIX-5: publish writes a claim's speaker as ``<name> (<stance>): `` and a question's as
    ``<name>: ``, and a seat's name is free text that may hold ``: `` itself. The speaker was taken
    off up to the first ``: ``, so the rest of it ("House (support): ") stayed on the words and the
    follow-up's own statement of those words was never found: "Not examined in this debate" for a
    statement it took up. The words are what stands after the first ``: `` that leaves a statement
    of the ledger, so a statement that holds ``: `` of its own is found whole, never cut at it."""
    doc = document(recalled={"carried": [
        {"from_debate_id": PARENT, "label": "A3", "state": "contested",
         "text": "Dr: House (support): Speed costs."},
        {"from_debate_id": PARENT, "label": "Q3", "state": "unanswered",
         "text": "Dr: House: Which suite?"},
        {"from_debate_id": PARENT, "label": "A4", "state": "open",
         "text": "Dr: House (oppose): Never taken up."},
    ]})  # fmt: skip
    assert [(c.label, c.own_state, c.own_label) for c in doc.carried] == [
        ("A3", "agreed", "B1"),  # this debate's B1 says "Speed costs."
        ("Q3", "unanswered", "Q1"),  # this debate's Q1 says "Which suite?"
        ("A4", "not_examined", None),
    ]
    two = document(
        ledger={**LEDGER, "claims": [claim("B1", B, "agreed", "Output falls."),
                                     claim("C1", C, "open", "Note: output falls.")]},
        recalled={"carried": [{"from_debate_id": PARENT, "label": "A1", "state": "open",
                               "text": "Lin (support): Note: output falls."}]},
    )  # fmt: skip
    assert [(c.own_state, c.own_label) for c in two.carried] == [
        ("open", "C1")  # the statement whole, not B1's shorter one behind its second colon
    ]


def test_the_document_schema_equals_the_golden_file():
    current = Document.model_json_schema(by_alias=True)
    if os.environ.get("AD_WRITE_GOLDEN") == "1":
        GOLDEN.write_text(json.dumps(current, indent=1, sort_keys=True) + "\n", "utf-8")
    assert json.loads(GOLDEN.read_text("utf-8")) == current


def test_the_method_judge_is_the_model_the_judge_was_started_with():
    """R1 lenses:ADENG-1: a seat's stored model is not the judge's. Who knows what the judge ran
    on hands it over (None: the CLI's own default); a document built from old rows alone keeps
    naming the seat's model, as it did."""
    debate = {"id": "00000000-0000-0000-0000-0000000000dd", "topic": "Fast tests?", "language": "en",
              "status": "completed", "status_reason": "max_rounds", "rounds": 3, "config": {}}  # fmt: skip
    stages, synthesis, events = ["opening", "closing"], no_synthesis("JUDGE_FAILED"), (1, 40)

    seated = build(debate, SEATS, stages, SPEECHES, LEDGER, synthesis, events, judge_model="opus")
    assert (seated.method.judge.kind, seated.method.judge.model) == ("claude_code", "opus")
    default = build(debate, SEATS, stages, SPEECHES, LEDGER, synthesis, events, judge_model=None)
    assert (default.method.judge.kind, default.method.judge.model) == ("claude_code", None)
    assert "Judge: claude_code" in markdown(default) and "Judge: claude_code opus" in markdown(
        seated
    )

    # No judge seat: the judge runs on the first local debater's CLI with no model, whatever
    # model that debater was seated with.
    unseated = [
        {**s, "model": "haiku"} if s["id"] == A else s for s in SEATS if s["stance"] != "judge"
    ]
    lone = build(debate, unseated, stages, SPEECHES, LEDGER, synthesis, events, judge_model=None)
    assert (lone.method.judge.kind, lone.method.judge.model) == ("claude_code", None)
    assert lone.method.judge.model != unseated[0]["model"]


def test_the_chinese_markdown_heads_the_open_claims_as_open_too():
    """R2 lenses:ADENG-24: ADENG-9 was fixed in English alone; the Chinese heading of the same
    list said "未经质询", not cross-examined, which is the word the unexamined blind spot has."""
    zh = catalogue("zh")

    lines = markdown(document(language="zh")).splitlines()

    assert f"### {zh['result.md.state.open']}" in lines
    assert zh["result.md.state.open"] == "未决"  # an open state, in the product's own word
    assert "未经" not in zh["result.md.state.open"]


def test_the_markdown_heads_the_open_claims_as_open_and_counts_debates_recalled():
    """R1 lenses:ADENG-9: the claim map's list of claims in state `open` was headed
    "Unexamined", though such a claim may carry a reply (F52); and the method's memory line
    said "Memory items recalled" while it counted the debates recalled, at most three."""
    text = markdown(document())

    assert "### Open" in text.splitlines()
    assert "### Unexamined" not in text.splitlines()  # "### Unexamined claim" is a blind spot's
    assert [line for line in text.splitlines() if "recalled" in line.lower()] == [
        "- Earlier debates recalled: 0"
    ]


def test_the_guides_name_the_verdict_s_open_limits_as_the_catalogue_does():
    """R3 lenses:CRITIC-3-3: the Chinese guide's verdict section listed 未经质询的主张, never
    cross-examined, among the "Limited by" counts, where the English says open claims and the
    catalogue says 未决的主张: since F52 an open claim may well have been examined."""
    import re

    root = Path(__file__).resolve().parents[2]
    web = json.loads((root / "web" / "src" / "locales" / "zh.report.json").read_text("utf-8"))
    english = (root / "docs" / "user_guide.md").read_text(encoding="utf-8")
    chinese = (root / "docs" / "user_guide_zh.md").read_text(encoding="utf-8")
    limited = re.search(r'"Limited by" \(([^)]*)\)', english)
    limits = re.search(r"“限制因素”（([^）]*)）", chinese)

    assert limited is not None and limited.group(1).startswith("open claims")
    assert limits is not None and limits.group(1).startswith("未决的主张")
    assert "未经质询" not in limits.group(1)
    assert web["report.limit_open"].endswith("未决的主张")
