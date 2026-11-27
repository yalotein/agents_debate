"""Pull seats: ``turns.next``, ``turns.submit``, ``turns.decline`` and ``seats.assign``.

Design 11 section 9.3, design 10 section 5, rulings B5 and B17. The runner offers a turn of a
``connected`` or ``human`` seat on its row; the holder takes it with ``turns.next`` and gets a
one-turn ``turn_token`` (only its SHA-256 is stored). A second ``turns.next`` by the same holder
returns the same turn with a new token, and the old one answers ``SEAT_NOT_YOURS``. A turn is
answered once: another answer gets ``TURN_ALREADY_CLOSED``; the same speech, or the same
decline, sent again after its answer was lost is answered ``submitted`` again, by the rule B17
gives ``turns.next`` (ADENG-22, ADENG-3). The API stores the text and marks the turn
``submitted``; the runner accepts it in the transaction that stores the speech.

The holder of a connected seat is its agent (a seat token, or its owner's own credential with
``agent_id``); the holder of a human seat is the person ``seats.assign`` gave it to. A long poll
(``wait_s``, at most 25) opens one short transaction a second and holds none while it waits.
"""

from __future__ import annotations

import hmac
import json
import secrets
import time
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from ..errors import ApiError
from ..protocol.footer import PARSED, parse_speech
from ..providers.base import SPEECH_BYTES
from .agents import find, sha256
from .context import Ctx
from .debates import Debate, Strict, Text, _append_event, read

HUMAN_MAX = 8000  # characters a person may submit (design 11 section 3)
POLL_S = 1.0  # shortcut: a long poll reads once a second; wake on NOTIFY if load asks for it
Url = Annotated[
    str, StringConstraints(max_length=2048, pattern=r"^https?://\S+$")
]  # as the footer's


class NextRequest(Strict):
    agent_id: Text | None = Field(None, min_length=1, max_length=80)
    debate_id: UUID | None = None
    seat_id: UUID | None = None
    wait_s: int = Field(0, ge=0, le=25)


class SubmitRequest(Strict):
    turn_id: UUID
    turn_token: str = Field(min_length=1, max_length=100)
    text: Text = Field(min_length=1, max_length=65536)
    sources: list[Url] = Field(default_factory=list, max_length=12)


class DeclineRequest(Strict):
    turn_id: UUID
    turn_token: str = Field(min_length=1, max_length=100)
    reason: Text = Field("", max_length=500)


class AssignRequest(Strict):
    debate_id: UUID
    seat_id: UUID
    user_id: Text | None = Field(None, min_length=1, max_length=128)  # left out: the caller
    release: bool = False


class Obligation(BaseModel):
    label: str
    by: str


class Offered(BaseModel):
    """One turn for its holder. ``instruction`` and ``system_prompt`` hold debate text."""

    turn_id: UUID
    debate_id: UUID
    seat_id: UUID
    seat: str
    kind: str
    round: int
    stage: str
    instruction: str
    system_prompt: str
    policy: dict
    obligations: list[Obligation] = Field(default_factory=list)
    deadline_at: datetime
    turn_token: str


class Answered(BaseModel):
    turn_id: UUID
    status: Literal["submitted"]


def _holder(ctx: Ctx, agent_ref: str | None) -> tuple[str, str, dict]:
    """``(holder, SQL condition on the seat, its parameters)`` for this caller."""
    agent = getattr(ctx, "agent_id", None)
    if agent_ref is not None:
        found, owner, _ = find(ctx, agent_ref)
        if (agent and found != agent) or (not agent and owner != ctx.user_id):
            raise ApiError("SEAT_NOT_YOURS")
        agent = found
    if agent:
        ctx.conn.execute(  # the poll is the heartbeat
            "UPDATE agents_debate.agents SET last_seen_at = now(), status = 'healthy'"
            " WHERE id = %s",
            (agent,),
        )
        return f"agent:{agent}", "s.kind = 'connected' AND s.agent_id = %(who)s", {"who": agent}
    return f"user:{ctx.user_id}", "s.kind = 'human' AND s.user_id = %(who)s", {"who": ctx.user_id}


def _take(ctx: Ctx, req: NextRequest) -> Offered | None:
    holder, who, params = _holder(ctx, req.agent_id)
    where = [who]
    for name in ("debate_id", "seat_id"):
        if getattr(req, name) is not None:
            where.append(f"t.{name} = %({name})s")
            params[name] = getattr(req, name)
    row = ctx.conn.execute(
        "SELECT t.id, t.debate_id, t.seat_id, s.name, s.kind, t.round, t.stage, t.instruction,"
        " t.system_prompt, t.policy, t.obligations, t.deadline_at, t.status, t.attempt"
        " FROM agents_debate.turns t JOIN agents_debate.seats s ON s.id = t.seat_id"
        " JOIN agents_debate.debates d ON d.id = t.debate_id"
        f" WHERE {' AND '.join(where)} AND t.error_code IS NULL AND t.deadline_at > now()"
        " AND d.status IN ('running', 'paused')"
        " AND (t.status = 'offered' OR (t.status = 'claimed' AND t.claimed_by = %(holder)s))"
        " ORDER BY t.deadline_at LIMIT 1 FOR UPDATE OF t SKIP LOCKED",
        {**params, "holder": holder},
    ).fetchone()
    if row is None:
        return None
    token = secrets.token_urlsafe(32)  # a second call rotates it (B17)
    ctx.conn.execute(
        "UPDATE agents_debate.turns SET status = 'claimed', claimed_by = %s,"
        " claimed_at = coalesce(claimed_at, now()), token_sha256 = %s WHERE id = %s",
        (holder, sha256(token), row[0]),
    )
    if row[12] == "offered":
        _append_event(ctx, row[1], "turn.claimed",
                      {"turn_id": str(row[0]), "stage": row[6], "attempt": row[13]},
                      seat=(row[2], row[5]))  # fmt: skip
    names = ("turn_id", "debate_id", "seat_id", "seat", "kind", "round", "stage", "instruction",
             "system_prompt", "policy", "obligations", "deadline_at")  # fmt: skip
    fields = dict(zip(names, row))
    fields["obligations"] = fields["obligations"] or []
    return Offered(turn_token=token, **fields)


def next_turn(ctx: Ctx, req: NextRequest) -> Offered | None:
    """The holder's next turn, or None (HTTP 204) when none came within ``wait_s``."""
    from .. import db

    until = time.monotonic() + req.wait_s
    assert ctx.workspace is not None
    while True:
        with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
            found = _take(ctx, req)
        ctx.conn = None
        if found is not None or time.monotonic() >= until:
            return found
        time.sleep(min(POLL_S, max(0.0, until - time.monotonic())))


def _lock_turn(ctx: Ctx, turn_id: UUID) -> tuple:
    """Lock a turn's row: ``(status, claimed_by, token digest, open, error code, seat kind, the
    seat's agent owner, the text stored on it)``."""
    row: tuple[Any, ...] | None = ctx.conn.execute(
        "SELECT t.status, t.claimed_by, t.token_sha256, t.deadline_at > now(), t.error_code,"
        " s.kind, a.owner_user_id, t.text FROM agents_debate.turns t JOIN agents_debate.seats s"
        " ON s.id = t.seat_id LEFT JOIN agents_debate.agents a ON a.id = s.agent_id"
        " WHERE t.id = %s FOR UPDATE OF t",
        (turn_id,),
    ).fetchone()
    if row is None:
        raise ApiError("NOT_FOUND", {"object": "turn"})
    return row


def _mine(ctx: Ctx, claimed_by: str | None, owner: str | None) -> bool:
    """Whether the caller is the holder who claimed the turn."""
    agent = getattr(ctx, "agent_id", None)
    if agent:
        return claimed_by == f"agent:{agent}"
    return claimed_by == f"user:{ctx.user_id}" or (
        (claimed_by or "").startswith("agent:") and owner == ctx.user_id
    )


def _with_token(digest: str | None, token: str) -> bool:
    return digest is not None and hmac.compare_digest(digest, sha256(token))


def _claimed(ctx: Ctx, turn_id: UUID, token: str) -> str:
    """Lock a turn this caller holds with this token; returns the seat's kind."""
    status, claimed_by, digest, open_, code, kind, owner, _text = _lock_turn(ctx, turn_id)
    if not _mine(ctx, claimed_by, owner):
        raise ApiError("SEAT_NOT_YOURS")
    if status != "claimed" or code or not open_:  # answered, timed out or taken back
        raise ApiError("TURN_ALREADY_CLOSED")
    if not _with_token(digest, token):
        raise ApiError("SEAT_NOT_YOURS")  # a token a second turns.next replaced
    return str(kind)


def _stored_already(ctx: Ctx, req: SubmitRequest) -> bool:
    """Whether this very speech is stored already: the turn is ``submitted`` with it, or the
    runner accepted it (the row then keeps the prose, a footer living in the speech's metadata),
    with no failure's code, held by this caller with this token. A send made again after its
    answer was lost is then answered as the first one was, by the rule B17 gives ``turns.next``
    (ADENG-22); every other send on a closed turn is refused as before."""
    status, claimed_by, digest, _open, code, _kind, owner, text = _lock_turn(ctx, req.turn_id)
    if status not in ("submitted", "accepted") or code or text is None:
        return False
    if not _mine(ctx, claimed_by, owner) or not _with_token(digest, req.turn_token):
        return False
    if text == req.text:
        return True
    parsed = parse_speech(req.text)
    return parsed.parse == PARSED and text == parsed.prose


def submit(ctx: Ctx, req: SubmitRequest) -> Answered:
    if _stored_already(ctx, req):  # the first submit committed; its answer was lost
        return Answered(turn_id=req.turn_id, status="submitted")
    human = _claimed(ctx, req.turn_id, req.turn_token) == "human"
    prose_len = len(req.text)
    if human:
        parsed = parse_speech(req.text)
        if parsed.parse == PARSED:
            prose_len = len(parsed.prose)
    if len(req.text.encode()) > SPEECH_BYTES or (human and prose_len > HUMAN_MAX):
        raise ApiError("VALIDATION_ERROR", {"fields": [{"field": "text", "reason": "too_long"}]})
    ctx.conn.execute(
        "UPDATE agents_debate.turns SET status = 'submitted', text = %s, sources = %s::jsonb"
        " WHERE id = %s",
        (req.text, _json(req.sources), req.turn_id),
    )
    return Answered(turn_id=req.turn_id, status="submitted")


def _declined_already(ctx: Ctx, req: DeclineRequest) -> bool:
    """Whether this very decline is stored already: the turn is ``submitted`` with
    ``AGENT_DECLINED``, or the runner stored its failure (the row is then ``failed`` with the same
    code and keeps the claim), held by this caller with this token. A send made again after its
    answer was lost is answered as the first one was, by the rule ``_stored_already`` gives
    ``turns.submit`` (ADENG-22, ADENG-3); every other send on a closed turn is refused as before."""
    status, claimed_by, digest, _open, code, _kind, owner, _text = _lock_turn(ctx, req.turn_id)
    return (
        status in ("submitted", "failed")
        and code == "AGENT_DECLINED"
        and _mine(ctx, claimed_by, owner)
        and _with_token(digest, req.turn_token)
    )


def decline(ctx: Ctx, req: DeclineRequest) -> Answered:
    """``AGENT_DECLINED``: the runner records ``speech.failed`` and the breaker counts it."""
    if _declined_already(ctx, req):  # the first decline committed; its answer was lost
        return Answered(turn_id=req.turn_id, status="submitted")
    _claimed(ctx, req.turn_id, req.turn_token)
    ctx.conn.execute(
        "UPDATE agents_debate.turns SET status = 'submitted', error_code = 'AGENT_DECLINED',"
        " meta = meta || %s::jsonb WHERE id = %s",
        (_json({"decline_reason": req.reason}), req.turn_id),
    )
    return Answered(turn_id=req.turn_id, status="submitted")


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def assign(ctx: Ctx, req: AssignRequest) -> Debate:
    """A member takes a free human seat; a host gives one to anyone or frees it."""
    row = ctx.conn.execute(
        "SELECT d.created_by, d.status, s.kind, s.user_id, s.position FROM agents_debate.debates d"
        " JOIN agents_debate.seats s ON s.debate_id = d.id WHERE d.id = %s AND s.id = %s"
        " FOR UPDATE OF d",
        (req.debate_id, req.seat_id),
    ).fetchone()
    if row is None:
        raise ApiError("NOT_FOUND", {"object": "seat"})
    created_by, status, kind, held_by, position = row
    if kind != "human":
        raise ApiError("VALIDATION_ERROR", {"fields": [{"field": "seat_id", "reason": "invalid"}]})
    if status in ("completed", "stopped", "failed"):
        raise ApiError("DEBATE_STATE_CONFLICT", {"status": status})
    target = None if req.release else (req.user_id or ctx.user_id)
    host = created_by == ctx.user_id or ctx.role == "owner"
    if not host and not (held_by in (None, ctx.user_id) and target in (None, ctx.user_id)):
        raise ApiError("SEAT_TAKEN" if held_by not in (None, ctx.user_id) else "HOST_REQUIRED")
    seat_held_by(ctx, req.seat_id, req.debate_id, position, target)
    return read(ctx, req.debate_id)


def seat_held_by(ctx: Ctx, seat_id: UUID, debate_id: UUID, position: int, user: str | None) -> None:
    """The human seat is ``user``'s from now on (None: nobody's, free to take). A turn its old
    holder claimed goes back on offer; the event and the audit row say who holds it."""
    ctx.conn.execute("UPDATE agents_debate.seats SET user_id = %s WHERE id = %s", (user, seat_id))
    ctx.conn.execute(  # a turn the old holder took goes back on offer for the new one
        "UPDATE agents_debate.turns SET status = 'offered', claimed_by = NULL,"
        " claimed_at = NULL, token_sha256 = NULL WHERE seat_id = %s AND status = 'claimed'",
        (seat_id,),
    )
    _append_event(
        ctx, debate_id, "seat.assigned", {"seat_id": str(seat_id), "position": position, "user_id": user}
    )  # fmt: skip
    ctx.conn.execute(
        "INSERT INTO agents_debate.audit_log (tenant, actor_user_id, action, target, detail,"
        " request_id) VALUES (%s, %s, 'seat.assigned', %s, %s::jsonb, %s)",
        (ctx.workspace, ctx.user_id, str(seat_id),
         _json({"actor_kind": "user", "user_id": user}), ctx.request_id),
    )  # fmt: skip
