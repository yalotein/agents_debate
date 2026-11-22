"""``events.list``: the stored events of one debate, in ``seq`` order (design 10 sections 4, 6).

``EVENT_TYPES`` is the catalogue: every stored type any code may write. ``tests/test_event_
catalog.py`` fails when code writes a type that is not in it. A long poll (``wait_s``) holds no
database connection while it waits: each read is its own short transaction behind the workspace
gate, and a wake-up from the process's ``LISTEN ad_events`` connection (``live.HUB``) asks for
the next read. The stream form (``faces/stream.py``) reads through the same functions.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ..errors import ApiError
from ..identity import display_name
from .context import Ctx

#: Stored types (design 10 section 4): Waves 4, 5, 7 and 8, and the archive import (ruling F29).
EVENT_TYPES = (
    "debate.created", "debate.updated", "debate.imported", "speech.imported",
    "debate.queued", "debate.started", "debate.resumed", "round.started", "turn.offered",
    "turn.claimed", "speech.accepted", "speech.failed", "seat.assigned", "seat.muted",
    "intervention.posted", "intervention.delivered", "intervention.dropped", "control.paused",
    "control.resumed", "control.stop_requested", "result.ready", "debate.completed",
    "claim.added", "claim.status_changed", "reply.added", "question.added", "question.answered",
    "blind_spot.added", "memory.recalled", "memory.published",
)  # fmt: skip
#: Frames with no ``seq``: sent to live readers only, never stored or replayed.
LIVE_FRAMES = ("presence", "turn.progress", "ping", "reset")
COLUMNS = "seq, type, actor_kind, actor_id, round, seat_id, payload, created_at"


class EventsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    debate_id: UUID
    after_seq: int = Field(0, ge=0)
    limit: int = Field(50, ge=1, le=200)
    wait_s: int = Field(0, ge=0, le=25)  # a long poll: the live feed of an agent


class Actor(BaseModel):
    kind: Literal["system", "runner", "seat", "user"]
    id: str | None


class Event(BaseModel):
    """The envelope; a breaking change raises ``v``."""

    v: Literal[1]
    debate_id: UUID
    seq: int
    type: str
    at: datetime
    actor: Actor
    round: int | None
    seat_id: UUID | None
    payload: dict[str, Any]


class EventPage(BaseModel):
    items: list[Event]
    last_seq: int  # the debate's newest seq: more pages follow while items end below it


def read_page(ctx: Ctx, debate_id: UUID, after_seq: int, limit: int) -> EventPage:
    """One short transaction: the events after ``after_seq``; the gate checks membership."""
    from .. import db

    with db.tenant(ctx.workspace or "", ctx.user_id) as (conn, _role):
        head = conn.execute(
            "SELECT next_seq - 1 FROM agents_debate.debates WHERE id = %s", (debate_id,)
        ).fetchone()
        if head is None:
            raise ApiError("NOT_FOUND", {"object": "debate"})
        rows = conn.execute(
            f"SELECT {COLUMNS} FROM agents_debate.events WHERE debate_id = %s AND seq > %s"
            " ORDER BY seq LIMIT %s",
            (debate_id, after_seq, limit),
        ).fetchall()
    return EventPage(items=[envelope(debate_id, row) for row in rows], last_seq=head[0])


def envelope(debate_id: UUID, row: tuple) -> Event:
    seq, kind, actor_kind, actor_id, round_, seat_id, payload, at = row
    return Event(
        v=1, debate_id=debate_id, seq=seq, type=kind, at=at,
        actor=Actor(kind=actor_kind, id=actor_id), round=round_, seat_id=seat_id, payload=payload,
    )  # fmt: skip


def room(ctx: Ctx, debate_id: UUID) -> tuple[str, dict | None]:
    """The caller's room role (``host`` or ``participant``) and the turn in flight, if any."""
    from .. import db

    with db.tenant(ctx.workspace or "", ctx.user_id) as (conn, role):
        row = conn.execute(
            "SELECT d.created_by, t.id::text, t.status, t.claimed_at IS NOT NULL,"
            " floor(extract(epoch FROM now() -"
            " CASE WHEN t.status = 'claimed' AND t.claimed_at IS NOT NULL"
            " THEN t.claimed_at ELSE t.created_at END))"
            " FROM agents_debate.debates d LEFT JOIN agents_debate.turns t"
            " ON t.id = d.current_turn_id AND t.status IN ('offered', 'claimed')"
            " WHERE d.id = %s",
            (debate_id,),
        ).fetchone()
    if row is None:
        raise ApiError("NOT_FOUND", {"object": "debate"})
    host = row[0] == ctx.user_id or role == "owner"
    # shortcut: a CLI answers in one piece, so searching and writing cannot be told apart yet;
    # report "offered" until claimed, then "writing" until a seat reports its phase (NEW-256).
    if row[1]:
        phase = "writing" if row[2] == "claimed" and row[3] else "offered"
        turn: dict | None = {
            "turn_id": row[1],
            "phase": phase,
            "elapsed_s": max(0, int(row[4] or 0)),
        }
    else:
        turn = None
    return ("host" if host else "participant"), turn


def presence_person(ctx: Ctx, role: str) -> dict[str, str]:
    """One ``presence`` frame entry, named with ruling F40 (same as interventions)."""
    assert ctx.principal is not None
    return {
        "user_id": ctx.user_id,
        "display_name": display_name(ctx.principal.email, ctx.user_id),
        "role": role,
    }


def list_events(ctx: Ctx, req: EventsRequest) -> EventPage:
    """A page after ``after_seq``; with ``wait_s`` it waits for the first new event."""
    from .live import HUB

    page = read_page(ctx, req.debate_id, req.after_seq, req.limit)
    if page.items or not req.wait_s:
        return page
    deadline = time.monotonic() + req.wait_s
    with HUB.watching(str(req.debate_id), ctx.user_id) as woken:
        page = read_page(ctx, req.debate_id, req.after_seq, req.limit)  # read after subscribing
        while not page.items and (left := deadline - time.monotonic()) > 0:
            if woken.wait(left):
                woken.clear()
                page = read_page(ctx, req.debate_id, req.after_seq, req.limit)
    return page
