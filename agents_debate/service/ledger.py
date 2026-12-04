"""``ledger.get``: the claim ledger of a debate as it stands (design 11 section 4, row 7.2).

The runner writes it with each accepted speech (``runner/ledger.py``), so it can be read while
the debate runs. Seats are named by id; ``seat_id`` null on a question means the room asked it.
Each evidence item holds the states the hub measured (design 11 section 6, row 7.4): ``cited``,
``reachable`` and ``grounded`` from the speech, and on a claim's own sources ``contradicted``,
computed here from the replies.
Every text here was written by an agent or a person: untrusted, for the reader to fence.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import BaseModel

from ..errors import ApiError
from ..protocol.evidence import contradicted
from .context import Ctx
from .debates import DebateRef

if TYPE_CHECKING:  # the CLI imports this module without the server extra
    import psycopg


class Reply(BaseModel):
    seat_id: UUID
    round: int
    move: str
    text: str
    evidence: list[dict[str, Any]]
    answered_round: int | None
    withdrawn_round: int | None


class Claim(BaseModel):
    label: str
    seat_id: UUID
    round: int
    text: str
    evidence: list[dict[str, Any]]
    status: str
    replies: list[Reply]


class Question(BaseModel):
    label: str
    seat_id: UUID | None
    to_seat_id: UUID | None
    claim: str | None
    round: int
    text: str
    status: str


class BlindSpot(BaseModel):
    source: str
    text: str
    basis: list[str]


class Ledger(BaseModel):
    debate_id: UUID
    claims: list[Claim]
    questions: list[Question]
    blind_spots: list[BlindSpot]


def get(ctx: Ctx, req: DebateRef) -> Ledger:
    d = req.debate_id
    found = ctx.conn.execute("SELECT 1 FROM agents_debate.debates WHERE id = %s", (d,)).fetchone()
    if found is None:
        raise ApiError("NOT_FOUND", {"object": "debate"})
    return read(ctx.conn, d)


def read(conn: psycopg.Connection, d: UUID | str) -> Ledger:
    """The ledger's rows; also what the result document is computed from (row 7.5)."""
    replies: dict[UUID, list[Reply]] = {}
    for r in conn.execute(
        "SELECT claim_id, seat_id, round, move, text, evidence, answered_round, withdrawn_round"
        " FROM agents_debate.replies WHERE debate_id = %s ORDER BY event_seq",
        (d,),
    ):
        replies.setdefault(r[0], []).append(Reply(**dict(zip(Reply.model_fields, r[1:]))))

    def sourced(seat: UUID, evidence: list[dict], said: list[Reply]) -> list[dict]:
        flag = contradicted(
            seat, [(r.seat_id, r.move, r.withdrawn_round, r.evidence) for r in said]
        )
        return [{**e, "contradicted": flag} for e in evidence]

    claims = [
        Claim(label=c[1], seat_id=c[2], round=c[3], text=c[4], status=c[6],
              evidence=sourced(c[2], c[5], replies.get(c[0], [])), replies=replies.get(c[0], []))
        for c in conn.execute(
            "SELECT id, label, seat_id, round, text, evidence, status FROM agents_debate.claims"
            " WHERE debate_id = %s ORDER BY event_seq", (d,))
    ]  # fmt: skip
    questions = [
        Question(**dict(zip(Question.model_fields, q)))
        for q in conn.execute(
            "SELECT q.label, q.seat_id, q.to_seat_id, c.label, q.round, q.text, q.status"
            " FROM agents_debate.questions q LEFT JOIN agents_debate.claims c ON c.id = q.claim_id"
            " WHERE q.debate_id = %s ORDER BY length(q.label), q.label", (d,))
    ]  # fmt: skip
    spots = [
        BlindSpot(source=s[0], text=s[1], basis=s[2])
        for s in conn.execute(
            "SELECT source, text, basis FROM agents_debate.blind_spots WHERE debate_id = %s"
            " ORDER BY event_seq", (d,))
    ]  # fmt: skip
    return Ledger(debate_id=UUID(str(d)), claims=claims, questions=questions, blind_spots=spots)
