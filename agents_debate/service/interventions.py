"""``interventions.post``: a person in the room speaks up (design 10 section 6; RC-20).

An intervention is a row in a queue, never a slot: it gets its ``seq`` under the debate's row
lock, so everyone sees one order, and the runner hands every waiting one to the next speaker at
a turn boundary, in that order, with the sender's name. A question to one seat waits for that
seat's turn. With ``config.interventions = "hosts"`` only a host may post (``HOST_REQUIRED``);
the default ``"all"`` lets every member. Limits: 2,000 characters, 50 waiting per debate, 200
per debate, and 10 a minute per credential (``live.RATES``).
"""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from ..errors import ApiError
from .context import Ctx
from .debates import Strict, Text, _append_event

WAITING_MAX, TOTAL_MAX = 50, 200
OPEN = ("queued", "running", "paused")


class InterventionRequest(Strict):
    debate_id: UUID
    kind: Literal["comment", "question", "flag"] = "comment"
    text: Text = Field(min_length=1, max_length=2000)
    target_seat: UUID | None = None
    idempotency_key: str | None = Field(None, min_length=1, max_length=128)


class Intervention(BaseModel):
    intervention_id: UUID
    status: Literal["queued", "delivered", "dropped"]
    event_seq: int


def sender_name(ctx: Ctx) -> str:
    """What the room and the debaters see: the part of the email before the @, else the id."""
    if ctx.sender:  # a bridge speaks for a bound person: the name the owner gave
        return ctx.sender
    email = ctx.principal.email if ctx.principal else None
    return (email or "").split("@")[0] or ctx.user_id


def post(ctx: Ctx, req: InterventionRequest) -> Intervention:
    row = ctx.conn.execute(
        "SELECT status, created_by, config->>'interventions' FROM agents_debate.debates"
        " WHERE id = %s FOR UPDATE",
        (req.debate_id,),
    ).fetchone()
    if row is None:
        raise ApiError("NOT_FOUND", {"object": "debate"})
    if row[2] == "hosts":  # config.interventions: participants only read
        ctx.require_host(row[1])
    if req.idempotency_key:  # the same key again: the intervention that exists (ruling B9)
        same = ctx.conn.execute(
            "SELECT id, status, event_seq FROM agents_debate.interventions"
            " WHERE debate_id = %s AND user_id = %s AND idempotency_key = %s",
            (req.debate_id, ctx.user_id, req.idempotency_key),
        ).fetchone()
        if same:
            return Intervention(intervention_id=same[0], status=same[1], event_seq=same[2])
    if row[0] not in OPEN:
        raise ApiError("DEBATE_STATE_CONFLICT", {"status": row[0]})
    if (
        req.target_seat
        and not ctx.conn.execute(
            "SELECT 1 FROM agents_debate.seats WHERE debate_id = %s AND id = %s AND stance <> 'judge'",
            (req.debate_id, req.target_seat),
        ).fetchone()
    ):
        raise ApiError(
            "VALIDATION_ERROR", {"fields": [{"field": "target_seat", "reason": "invalid"}]}
        )
    waiting, total = ctx.conn.execute(
        "SELECT count(*) FILTER (WHERE status = 'queued'), count(*)"
        " FROM agents_debate.interventions WHERE debate_id = %s",
        (req.debate_id,),
    ).fetchone()
    if waiting >= WAITING_MAX or total >= TOTAL_MAX:
        raise ApiError("INTERVENTION_QUEUE_FULL", {"waiting": waiting, "total": total})
    name = sender_name(ctx)
    (intervention_id,) = ctx.conn.execute(
        "INSERT INTO agents_debate.interventions (tenant, debate_id, user_id, display_name, kind,"
        " target_seat_id, text, idempotency_key) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
        " RETURNING id",
        (ctx.workspace, req.debate_id, ctx.user_id, name, req.kind, req.target_seat, req.text,
         req.idempotency_key),
    ).fetchone()  # fmt: skip
    seq = _append_event(
        ctx, req.debate_id, "intervention.posted",
        {"intervention_id": str(intervention_id), "kind": req.kind, "sender": name,
         "target_seat_id": str(req.target_seat) if req.target_seat else None, "text": req.text,
         **({"via": ctx.channel} if ctx.channel else {})},
    )  # fmt: skip
    ctx.conn.execute(
        "UPDATE agents_debate.interventions SET event_seq = %s WHERE id = %s",
        (seq, intervention_id),
    )
    return Intervention(intervention_id=intervention_id, status="queued", event_seq=seq)
