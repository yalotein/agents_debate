"""The lineage and memory rows without services (I-039): the own state a stored result's carried
items are read with, and what a row of ``debates.list`` says of its record and of its memory. The
same on real services is the live Check ``tests/web/test_followup_lineage_live.py``."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from agents_debate.engine.judge import no_synthesis
from agents_debate.identity import Platform
from agents_debate.protocol.result import Publication, build
from agents_debate.service import debates, results
from agents_debate.service.context import Ctx

A, B = (f"00000000-0000-0000-0000-00000000000{n}" for n in (1, 2))
D = UUID("00000000-0000-0000-0000-0000000000dd")
PARENT = "11111111-1111-4111-8111-111111111111"
WHEN = datetime(2026, 11, 26, tzinfo=UTC)
SEATS = [
    {"id": A, "name": "Ada", "stance": "support", "kind": "claude_code"},
    {"id": B, "name": "Bo", "stance": "oppose", "kind": "claude_code"},
]
#: A ledger as ``ledger.get`` gives it: A2 conceded, and a question that was answered.
BOOK = {
    "claims": [{"label": "A2", "seat_id": A, "round": 1, "text": "Flakes vanish.", "evidence": [],
                "status": "conceded", "replies": []}],
    "questions": [{"label": "Q2", "seat_id": None, "to_seat_id": None, "claim": None, "round": 2,
                   "text": "Cost?", "status": "answered"}],
    "blind_spots": [],
}  # fmt: skip
#: The same rows as the ``claims`` and ``questions`` tables hold them.
CLAIM_ROW = ("c2", "A2", A, 1, "Flakes vanish.", [], "conceded")
QUESTION_ROW = ("Q2", None, None, None, 2, "Cost?", "answered")
#: What a follow-up was given at its start, as ``memory.recalled`` holds it.
CARRIED = [
    {"from_debate_id": PARENT, "label": "A2", "state": "contested", "text": "Ada: Flakes vanish."},
    {"from_debate_id": PARENT, "label": "Q2", "state": "unanswered", "text": "room: Cost?"},
    {"from_debate_id": PARENT, "label": "A9", "state": "contested", "text": "Ada: Never taken up."},
]  # fmt: skip


class Rows(list):
    """A statement's rows as psycopg gives them: iterable, with ``fetchone`` and ``fetchall``."""

    def fetchone(self):
        return self[0] if self else None

    def fetchall(self):
        return self


class Stored:
    """A connection that answers each statement with its next rows, in order."""

    def __init__(self, *answers: list) -> None:
        self.answers = list(answers)
        self.statements: list[str] = []

    def execute(self, sql: str, params: tuple = ()) -> Rows:
        self.statements.append(sql)
        return Rows(self.answers.pop(0) if self.answers else [])


def ctx(conn) -> Ctx:
    return Ctx(None, "en", "req_test", Platform("http://127.0.0.1:9"), "team_x", conn=conn)


def stored(carried: list[dict]) -> dict:
    """A complete document as ``compose`` stores one, with ``carried`` as given."""
    doc = build(
        {
            "id": D,
            "topic": "Fast tests?",
            "language": "en",
            "status": "stopped",
            "status_reason": "stopped_by_host",
            "rounds": 0,
            "config": {},
        },
        SEATS,
        [],
        [],
        BOOK,
        no_synthesis("STOPPED"),
        (1, 9),
    )
    return {**doc.model_dump(mode="json"), "carried": carried}


def test_a_result_stored_before_the_own_state_is_read_from_the_ledger():
    """A result is written once and never written back: one stored before a carried item's own
    state has it read from the ledger whenever it is read (A9 was never taken up), and nothing is
    written. One stored while the state was found by the label alone (it has ``own_state`` and no
    ``own_label``: the state of whatever item of that label this debate had, K:SVC-2) has both read
    again by the item's words. One that holds both is returned as it is stored, and the ledger,
    with the debate's replies, is not read."""
    read = ["agents_debate.results", "agents_debate.replies", "agents_debate.claims",
            "agents_debate.questions", "agents_debate.blind_spots"]  # fmt: skip
    old = [{key: value for key, value in item.items() if key != "own_state"} for item in CARRIED]
    conn = Stored([(stored(old), "# Fast tests?", WHEN, None)], [], [CLAIM_ROW], [QUESTION_ROW])
    got = results.get(ctx(conn), debates.DebateRef(debate_id=D))
    assert [(c.label, c.state, c.own_state, c.own_label) for c in got.carried] == [
        ("A2", "contested", "conceded", "A2"), ("Q2", "unanswered", "answered", "Q2"),
        ("A9", "contested", "not_examined", None),
    ]  # fmt: skip
    assert [sql.split(" FROM ")[1].split(" ")[0] for sql in conn.statements] == read

    by_label = [
        {**item, "own_state": "agreed"} for item in CARRIED
    ]  # no `own_label`: an older read
    conn = Stored(
        [(stored(by_label), "# Fast tests?", WHEN, None)], [], [CLAIM_ROW], [QUESTION_ROW]
    )
    again = results.get(ctx(conn), debates.DebateRef(debate_id=D))
    assert [(c.own_state, c.own_label) for c in again.carried] == [
        ("conceded", "A2"), ("answered", "Q2"), ("not_examined", None)]  # fmt: skip
    assert [sql.split(" FROM ")[1].split(" ")[0] for sql in conn.statements] == read

    new = [{**item, "own_state": "agreed", "own_label": "Z9"} for item in CARRIED]
    conn = Stored([(stored(new), "# Fast tests?", WHEN, None)])
    stored_both = results.get(ctx(conn), debates.DebateRef(debate_id=D))
    assert [(c.own_state, c.own_label) for c in stored_both.carried] == [("agreed", "Z9")] * 3
    assert len(conn.statements) == 1 and conn.answers == []


# -- what a row of debates.list says of its record ---------------------------------------------


def row_of(id_: int, record: dict | None = None) -> tuple:
    """A row of the list's statement: the summary, then what the list says of its record."""
    summary = (
        UUID(int=id_),
        "",
        "Fast tests?",
        "en",
        "completed",
        "max_rounds",
        "u",
        WHEN,
        WHEN,
        3,
        False,
        3,
        {"claude_code": 2},
        PARENT,
    )
    return (*summary, record)  # fmt: skip


def test_a_listed_debate_says_what_its_record_holds_and_nothing_long():
    """I-039: beside its summary each row of the list carries what its record says in short, for the
    lineage line: the verdict of a decided synthesis, its claims by final state (every state, zero
    where none) and the labels it carried from its parent; a debate with no record carries none.
    The judge's text and the recalled lines are not read: the list is polled while a debate runs."""
    judged = row_of(
        1,
        {
            "verdict": {"recommendation": "Ship it.", "confidence": 0.6},
            "claims": {"contested": 2, "agreed": 1},
            "carried": ["A2", "Q1"],
        },
    )
    conn = Stored([judged, row_of(2)], [])  # the second: a draft, with no result and no recall
    one, two = debates.list_debates(ctx(conn), debates.ListRequest()).items
    assert (one.verdict.recommendation, one.verdict.confidence) == ("Ship it.", 0.6)
    assert one.claims == {"agreed": 1, "contested": 2, "unanswered": 0, "open": 0, "conceded": 0}
    assert (one.carried, one.from_debate_id, one.topic) == (
        ["A2", "Q1"],
        UUID(PARENT),
        "Fast tests?",
    )
    assert (two.verdict, two.claims, two.carried) == (None, dict.fromkeys(one.claims, 0), [])
    sql = conn.statements[0]
    assert " LEFT JOIN LATERAL (" in sql and ") in_short ON true" in sql
    for table in ("agents_debate.results", "agents_debate.events", "agents_debate.claims"):
        assert table in sql, table
    assert "'debate.imported'" in sql and "'memory.recalled'" in sql
    for long_part in ("-> 'text'", "-> 'lines'", "'markdown'"):
        assert long_part not in sql, long_part


def test_a_listed_debate_says_what_memory_gave_it_and_what_it_added():
    """I-039: for the workspace memory page each row of the list says how many earlier
    investigations were recalled into the debate when it started (null for one that never did: a
    draft, an imported archive) and what ``memory.publish`` wrote for it, or null. The recalled
    lines themselves are not read."""
    published = {
        "investigation_id": D,
        "by": "u-host",
        "at": "2026-11-26T02:00:00Z",
        "include": ["agreed"],
        "counts": {"findings": 3, "open": 1, "ruled_out": 1, "sources": 2},
    }
    rows = [
        row_of(1, {"recalled": 2, "published": published}),
        row_of(2, {"recalled": 0}),
        row_of(3),
    ]
    conn = Stored(rows)
    one, two, none = debates.list_debates(ctx(conn), debates.ListRequest()).items
    assert (one.recalled, one.published) == (2, Publication.model_validate(published))
    assert (two.recalled, two.published) == (0, None)
    assert (none.recalled, none.published) == (None, None)  # no record at all
    sql = conn.statements[0]
    for part in ("'recalled'", "'published'", "investigations", "meta -> 'memory' -> 'published'"):
        assert part in sql, part
    assert "-> 'lines'" not in sql


def test_a_listed_debate_takes_a_confidence_only_when_the_record_holds_a_number():
    """K:SVC-6: an imported archive's synthesis is whatever its old file said. A confidence that is
    not a JSON number is read as none and the list still answers with the verdict; a number is kept.
    Before, one word in one record failed the list of the whole workspace. The same on real services,
    from an imported archive, is ``tests/service/test_import_archive_live.py``."""
    said = [("high", None), ("0.7", None), (True, None), (0.7, 0.7), (None, None)]
    rows = [row_of(n, {"verdict": {"recommendation": "Ship it.", "confidence": c}}) for n, (c, _) in enumerate(said, 1)]  # fmt: skip
    rows.append(row_of(len(said) + 1, {"verdict": {"recommendation": "Ship it."}}))  # none said
    items = debates.list_debates(ctx(Stored(rows)), debates.ListRequest()).items
    assert [(i.verdict.recommendation, i.verdict.confidence) for i in items] == [
        ("Ship it.", kept) for _, kept in [*said, (None, None)]
    ]  # fmt: skip
