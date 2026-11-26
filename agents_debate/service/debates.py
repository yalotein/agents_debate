"""Debate capabilities of Wave 4: create, list, get, update, delete (design 20 section 3.2).

Each function takes a :class:`~agents_debate.service.context.Ctx` whose transaction already
passed the workspace gate, so row-level security scopes every statement to one workspace.
A debate is a draft until ``debates.start`` queues it for a runner. A ``connected`` or ``a2a``
seat names a registered agent of that kind in the workspace (an ``a2a`` seat is shown as
``external``, with the host its turns go to); a ``human`` seat is held by its creator until
``seats.assign`` gives it to someone else, and keeps its holder through ``debates.update`` while
its name stays.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
from collections import Counter
from datetime import datetime
from urllib.parse import urlsplit
from collections.abc import Sequence
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from ..core.config import ENGINE_LINE_NAMES, MAX_AGENTS, MAX_BRIEF_CHARS, MAX_TOPIC_CHARS
from ..errors import ApiError
from ..i18n import resolve_debate_language
from ..protocol.result import CLAIM_MAP, Publication
from . import listed
from .context import Ctx

Status = Literal["draft", "queued", "running", "paused", "completed", "stopped", "failed"]
Kind = Literal["claude_code", "codex", "connected", "human", "a2a"]
AGENT_KINDS = ("connected", "a2a")  # seats that name a registered agent
LOCAL_KINDS = ("claude_code", "codex")  # the 4th --seat part is the model of these CLIs
LIVE = ("queued", "running", "paused")  # a debate in these states is never deleted
Text = Annotated[str, StringConstraints(strip_whitespace=True)]
IMPORTED = "coalesce(meta->>'source' = 'archive', false)"  # from import-archive (ruling F30)
#: The planned rounds; an imported debate has no config and planned what it held (F30).
ROUNDS = "coalesce((config->>'rounds')::int, round)"
COLUMNS = (
    "id, tenant, title, topic, brief, language, config, status, status_reason, round, "
    "created_by, created_at, started_at, ended_at, next_seq - 1, "
    + IMPORTED
    + ", meta->>'from_debate_id', "
    + ROUNDS
)
SUMMARY = (
    "id, title, topic, language, status, status_reason, created_by, created_at, ended_at, round"
)
#: The final states of a claim as the ledger names them (``protocol/result.py``): what a listed
#: debate's claims are counted by.
CLAIM_STATES = tuple(dict.fromkeys(CLAIM_MAP.values()))
#: Seats by kind, the judge's included, for the list page (design 32 section 7.3).
KINDS = (
    "(SELECT coalesce(jsonb_object_agg(kind, n), '{}'::jsonb) FROM (SELECT kind, count(*) AS n"
    " FROM agents_debate.seats s WHERE s.debate_id = d.id GROUP BY kind) k)"
)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Seat(Strict):
    name: Text = Field(min_length=1, max_length=80)
    stance: Literal["support", "oppose", "neutral", "judge"]
    kind: Kind
    role: Text = Field("", max_length=500)
    model: Text | None = Field(None, min_length=1, max_length=100)
    agent: Text | None = Field(None, min_length=1, max_length=80)  # a connected or a2a seat's


class Limits(Strict):
    """Wall-clock limits of one run (design 10 section 6). Pauses do not count as duration."""

    max_duration_minutes: int = Field(120, ge=1, le=1440)
    max_pause_minutes: int = Field(1440, ge=1, le=10080)


class MemorySettings(Strict):
    """Recalled lines go to an ``a2a`` seat only when this is on (B22, design 11 section 9.4)."""

    share_with_remote: bool = False


class Settings(Strict):
    rounds: int = Field(5, ge=3, le=20)
    early_stop: bool = True  # skip to closing once the claim ledger settles (design 11 section 5)
    web_search: bool = True
    interventions: Literal["all", "hosts"] = "all"  # "hosts": participants only read (design 10)
    limits: Limits = Field(default_factory=lambda: Limits.model_validate({}))
    memory: MemorySettings = Field(default_factory=lambda: MemorySettings.model_validate({}))


def _check_seats(seats: list[Seat] | None) -> list[Seat] | None:
    """2 to ``MAX_AGENTS`` debaters, at most one judge, unique names, a model only on a local CLI
    seat. The engine's constants bound what the engine runs (I-061)."""
    if seats is None:
        return None
    debaters = [seat for seat in seats if seat.stance != "judge"]
    if not 2 <= len(debaters) <= MAX_AGENTS or len(seats) - len(debaters) > 1:
        raise ValueError(f"2 to {MAX_AGENTS} debater seats and at most one judge seat")
    if len({seat.name for seat in seats}) != len(seats):
        raise ValueError("seat names must be unique")
    for seat in seats:
        # The engine writes lines named Human, System and Moderator, and the verdict is Judge:
        # a seat with such a name has them read as its own speeches. The judge seat itself
        # keeps the name the product gives it (ADENG-6).
        taken = seat.name.strip().casefold() in ENGINE_LINE_NAMES
        if taken and (seat.stance != "judge" or seat.name.casefold() != "judge"):
            raise ValueError(
                f"seat {seat.name!r} takes a name the engine writes its own lines under"
            )
    if any(seat.model and seat.kind not in LOCAL_KINDS for seat in seats):
        raise ValueError("a model is set only on a claude_code or codex seat")
    if any(bool(seat.agent) != (seat.kind in AGENT_KINDS) for seat in seats):
        raise ValueError("a connected or a2a seat, and only such a seat, names its agent")
    if any(seat.stance == "judge" and seat.kind not in LOCAL_KINDS for seat in seats):
        raise ValueError("the judge runs on a claude_code or codex seat")
    return seats


class DebateFields(Strict):
    """The bounds of ``topic``, ``brief`` and ``seats`` are the engine's (I-061); the web form
    reads them from this schema (``web/scripts/check-api.mjs``)."""

    topic: Text = Field(min_length=1, max_length=MAX_TOPIC_CHARS)
    title: Text = Field("", max_length=200)
    brief: Text = Field("", max_length=MAX_BRIEF_CHARS)
    language: Literal["en", "zh"] | None = None  # left out: settled from the topic (ruling F5)
    seats: list[Seat] = Field(min_length=2, max_length=MAX_AGENTS + 1)  # the judge's place is last
    config: Settings = Field(default_factory=lambda: Settings.model_validate({}))

    _seats = field_validator("seats")(_check_seats)


class CreateRequest(DebateFields):
    start: bool = False
    idempotency_key: str | None = Field(None, min_length=1, max_length=128)
    # A follow-up of an ended debate of the workspace (ruling B7): recorded as its parent, whose
    # published result start recalls first. The client copies or carries what it wants. Only a host
    # of that debate may start one (ruling F86): its creator or a workspace owner.
    from_debate_id: UUID | None = None


class DebateRef(Strict):
    debate_id: UUID


class UpdateRequest(DebateRef):
    """Only the fields sent change. ``seats`` and ``config`` are replaced whole."""

    topic: Text | None = Field(None, min_length=1, max_length=MAX_TOPIC_CHARS)
    title: Text | None = Field(None, max_length=200)
    brief: Text | None = Field(None, max_length=MAX_BRIEF_CHARS)
    language: Literal["en", "zh"] | None = None
    seats: list[Seat] | None = Field(None, min_length=2, max_length=MAX_AGENTS + 1)
    config: Settings | None = None

    _seats = field_validator("seats")(_check_seats)


class ListRequest(Strict):
    status: Status | None = None
    mine: bool = False
    q: str | None = Field(None, min_length=1, max_length=200)  # the topic contains it, any case
    limit: int = Field(50, ge=1, le=200)
    cursor: str | None = Field(None, max_length=200)


class SeatOut(Seat):
    id: UUID
    position: int
    status: str
    agent_id: UUID | None = None
    user_id: str | None = None  # who holds a human seat
    external: str | None = None  # an a2a seat: the host its turns go to
    imported_provider: str | None = None  # an imported seat's original provider (F30)


class DebateSummary(BaseModel):
    id: UUID
    title: str
    topic: str
    language: str | None
    status: Status
    status_reason: str | None
    created_by: str
    created_at: datetime
    ended_at: datetime | None
    round: int  # rounds done
    rounds: int  # rounds planned
    seats_by_kind: dict[str, int]
    imported: bool = False  # made by import-archive from an old JSON archive
    from_debate_id: UUID | None = None  # the parent of a follow-up (B7)


class Verdict(BaseModel):
    """What the judge's synthesis of a debate stated, for a row of the list: its recommendation
    and confidence. A synthesis that decided nothing is no verdict."""

    recommendation: str
    confidence: float | None = None


class ListedDebate(DebateSummary):
    """A row of ``debates.list``: the summary with what its record says in short (``listed.py``),
    for the lineage line and the memory page (design 33 sections 7.7 and 7.9)."""

    verdict: Verdict | None = None  # null without a decided synthesis
    claims: dict[str, int] = {}  # by final state, each state named
    carried: list[str] = []  # the labels it carried from its parent (B8)
    recalled: int | None = (
        None  # earlier investigations recalled at its start; null if it never started
    )
    published: Publication | None = None  # what memory.publish wrote for it

    @classmethod
    def of(cls, summary: dict, record: dict | None) -> ListedDebate:
        """The summary as the list's statement gives it, with what ``record`` says of the record
        (nothing, for a debate that has none)."""
        record = record or {}
        verdict, published = listed.verdict_of(record), record.get("published")
        return cls(**summary, verdict=Verdict(**verdict) if verdict else None,
                   claims={state: record.get("claims", {}).get(state, 0) for state in CLAIM_STATES},
                   carried=record.get("carried") or [], recalled=record.get("recalled"),
                   published=Publication.model_validate(published) if published else None)  # fmt: skip


class Debate(DebateSummary):
    workspace_id: str
    brief: str
    config: dict
    started_at: datetime | None
    last_seq: int
    seats: list[SeatOut]


class DebatePage(BaseModel):
    items: list[ListedDebate]
    next_cursor: str | None


def _refuse_kinds(seats: list[Seat] | None) -> None:
    """Codex is off unless enabled (D6); without it no runner will ever offer the kind."""
    codex_on = os.environ.get("AD_ENABLE_CODEX", "").strip() == "1"
    if not codex_on and any(seat.kind == "codex" for seat in seats or ()):
        raise ApiError("NO_RUNNER_FOR_KIND", {"kind": "codex"})


def _refuse_unheld(seats: Sequence[SeatOut]) -> None:
    """A human seat nobody holds would wait out every deadline: assign it or drop it first."""
    for i, seat in enumerate(seats):
        if seat.kind == "human" and not seat.user_id:
            raise ApiError(
                "VALIDATION_ERROR", {"fields": [{"field": f"seats.{i}", "reason": "required"}]}
            )


def _not_found() -> ApiError:
    return ApiError("NOT_FOUND", {"object": "debate"})


def _append_event(
    ctx: Ctx, debate_id: UUID, kind: str, payload: dict, *, seat: tuple | None = None
) -> int:
    """One stored event with the next ``seq`` of its debate (design 10 section 5, API form).
    ``seat`` = ``(seat_id, round)`` when a seat's holder acts."""
    row = ctx.conn.execute(
        "UPDATE agents_debate.debates SET next_seq = next_seq + 1 WHERE id = %s"
        " RETURNING next_seq - 1",
        (debate_id,),
    ).fetchone()
    seat_id, round_ = seat or (None, None)
    if ctx.channel:  # a bridge spoke for this person: the event says through which account
        payload = {**payload, "via": ctx.channel, "bridge_user_id": ctx.bridge}
    ctx.conn.execute(
        "INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, actor_id,"
        " round, seat_id, payload) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
        (ctx.workspace, debate_id, row[0], kind, "seat" if seat else "user",
         str(seat_id) if seat else ctx.user_id, round_, seat_id, json.dumps(payload)),
    )  # fmt: skip
    ctx.conn.execute("SELECT pg_notify('ad_events', %s)", (str(debate_id),))  # on commit
    return int(row[0])


def _put_seats(ctx: Ctx, debate_id: UUID, seats: list[Seat]) -> None:
    """A new human seat is held by its creator; one that keeps its name keeps its holder. A seat
    that names an agent holds a shared lock on that agent's row until the transaction ends, so
    the agent cannot be removed between the lookup here and the insert below (NEW-259)."""
    from .agents import find

    held = dict(
        ctx.conn.execute(
            "SELECT name, user_id FROM agents_debate.seats WHERE debate_id = %s AND kind = 'human'",
            (debate_id,),
        ).fetchall()
    )
    rows = [
        (ctx.workspace, debate_id, i, s.name, s.stance, s.role, s.kind, s.model,
         find(ctx, s.agent, s.kind, lock="key_share")[0] if s.agent else None,
         held.get(s.name, ctx.user_id) if s.kind == "human" else None)
        for i, s in enumerate(seats)
    ]  # fmt: skip
    ctx.conn.execute("DELETE FROM agents_debate.seats WHERE debate_id = %s", (debate_id,))
    with ctx.conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, role,"
            " kind, model, agent_id, user_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            rows,
        )


def _locked(ctx: Ctx, debate_id: UUID) -> tuple[str, str]:
    """``(created_by, status)`` of a debate, locked for this transaction."""
    row = ctx.conn.execute(
        "SELECT created_by, status FROM agents_debate.debates WHERE id = %s FOR UPDATE",
        (debate_id,),
    ).fetchone()
    if row is None:
        raise _not_found()
    return row[0], row[1]


def read(ctx: Ctx, debate_id: UUID) -> Debate:
    row = ctx.conn.execute(
        f"SELECT {COLUMNS} FROM agents_debate.debates WHERE id = %s", (debate_id,)
    ).fetchone()
    if row is None:
        raise _not_found()
    seats = ctx.conn.execute(
        "SELECT s.id, s.position, s.status, s.name, s.stance, s.kind, s.role, s.model,"
        " s.agent_id, s.user_id, a.name, a.interface_url, s.meta->>'imported_provider'"
        " FROM agents_debate.seats s LEFT JOIN agents_debate.agents"
        " a ON a.id = s.agent_id WHERE s.debate_id = %s ORDER BY s.position",
        (debate_id,),
    ).fetchall()
    id_, tenant, title, topic, brief, language, config, status, reason, round_ = row[:10]
    return Debate(
        id=id_,
        workspace_id=tenant,
        title=title,
        topic=topic,
        brief=brief,
        language=language,
        config=config,
        status=status,
        status_reason=reason,
        round=round_,
        created_by=row[10],
        created_at=row[11],
        started_at=row[12],
        ended_at=row[13],
        last_seq=row[14],
        imported=row[15],
        from_debate_id=row[16],
        rounds=row[17],
        seats_by_kind=dict(Counter(s[5] for s in seats)),
        seats=[
            SeatOut(id=s[0], position=s[1], status=s[2], name=s[3], stance=s[4], kind=s[5],
                    role=s[6], model=s[7], agent_id=s[8], user_id=s[9],
                    agent=s[10] if s[5] in AGENT_KINDS else None,
                    external=urlsplit(s[11]).hostname if s[5] == "a2a" and s[11] else None,
                    imported_provider=s[12])
            for s in seats
        ],
    )  # fmt: skip


def create(ctx: Ctx, req: CreateRequest) -> Debate:
    _refuse_kinds(req.seats)
    meta: dict[str, str] = {}
    if req.from_debate_id is not None:  # the parent: of this workspace (row security), ended
        created_by, status = _locked(ctx, req.from_debate_id)
        ctx.require_host(created_by)  # a follow-up is the host's (ruling F86), as publishing is
        if status in ("draft", *LIVE):
            raise ApiError("DEBATE_STATE_CONFLICT", {"status": status})
        meta["from_debate_id"] = str(req.from_debate_id)
    row = ctx.conn.execute(
        "INSERT INTO agents_debate.debates (tenant, title, topic, brief, language, config,"
        " created_by, idempotency_key, meta)"
        " VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s::jsonb)"
        " ON CONFLICT (tenant, created_by, idempotency_key) DO NOTHING RETURNING id",
        (
            ctx.workspace,
            req.title,
            req.topic,
            req.brief,
            resolve_debate_language(req.language, req.topic),
            req.config.model_dump_json(),
            ctx.user_id,
            req.idempotency_key,
            json.dumps(meta),
        ),
    ).fetchone()
    if row is None:  # the same key again: the debate that exists (ruling B9)
        row = ctx.conn.execute(
            "SELECT id FROM agents_debate.debates WHERE created_by = %s AND idempotency_key = %s",
            (ctx.user_id, req.idempotency_key),
        ).fetchone()
        return read(ctx, row[0])
    _put_seats(ctx, row[0], req.seats)
    _append_event(ctx, row[0], "debate.created", {"status": "draft"})
    if req.start:
        from .control import start

        return start(ctx, DebateRef(debate_id=row[0]))
    return read(ctx, row[0])


def get(ctx: Ctx, req: DebateRef) -> Debate:
    return read(ctx, req.debate_id)


def _cursor(created_at: datetime, id_: UUID) -> str:
    raw = json.dumps([created_at.isoformat(), str(id_)]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _after(cursor: str) -> tuple[datetime, UUID]:
    try:
        stamp, id_ = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        return datetime.fromisoformat(stamp), UUID(id_)
    except (binascii.Error, ValueError, TypeError):
        raise ApiError(
            "VALIDATION_ERROR", {"fields": [{"field": "cursor", "reason": "invalid"}]}
        ) from None


def list_debates(ctx: Ctx, req: ListRequest) -> DebatePage:
    """Newest first; ``cursor`` is opaque and continues after the last row of a page. Each row
    also says what its record holds in short (``listed.py``)."""
    where: list[str] = ["true"]
    params: list[object] = []
    if req.status:
        where.append("status = %s")
        params.append(req.status)
    if req.mine:
        where.append("created_by = %s")
        params.append(ctx.user_id)
    if req.q:  # strpos, not LIKE: % and _ in the search are plain text
        where.append("strpos(lower(topic), lower(%s)) > 0")
        params.append(req.q)
    if req.cursor:
        where.append("(created_at, id) < (%s, %s)")
        params += _after(req.cursor)
    rows = ctx.conn.execute(
        f"SELECT {SUMMARY}, {IMPORTED}, {ROUNDS}, {KINDS}, meta->>'from_debate_id',"
        f" in_short.record FROM agents_debate.debates d{listed.JOIN}"
        f" WHERE {' AND '.join(where)} ORDER BY created_at DESC, id DESC LIMIT %s",
        (*params, req.limit + 1),
    ).fetchall()
    names = [*SUMMARY.split(", "), "imported", "rounds", "seats_by_kind", "from_debate_id"]
    items = [ListedDebate.of(dict(zip(names, row)), row[len(names)]) for row in rows[: req.limit]]
    more = len(rows) > req.limit
    return DebatePage(
        items=items, next_cursor=_cursor(items[-1].created_at, items[-1].id) if more else None
    )


def update(ctx: Ctx, req: UpdateRequest) -> Debate:
    """A draft only; the host only. ``language`` sent empty is settled from the topic again."""
    created_by, status = _locked(ctx, req.debate_id)
    ctx.require_host(created_by)
    if status != "draft":
        raise ApiError("DEBATE_STATE_CONFLICT", {"status": status})
    changed = sorted(req.model_fields_set - {"debate_id"})
    sets, params = [], []
    for name in ("topic", "title", "brief"):
        if name in changed and getattr(req, name) is not None:
            sets.append(f"{name} = %s")
            params.append(getattr(req, name))
    if "language" in changed:
        topic = req.topic or read(ctx, req.debate_id).topic
        sets.append("language = %s")
        params.append(resolve_debate_language(req.language, topic))
    if "config" in changed:
        sets.append("config = %s::jsonb")
        params.append((req.config or Settings.model_validate({})).model_dump_json())
    if sets:
        ctx.conn.execute(
            f"UPDATE agents_debate.debates SET {', '.join(sets)} WHERE id = %s",
            (*params, req.debate_id),
        )
    if req.seats is not None:
        _refuse_kinds(req.seats)
        _put_seats(ctx, req.debate_id, req.seats)
    if changed:
        _append_event(ctx, req.debate_id, "debate.updated", {"fields": changed})
    return read(ctx, req.debate_id)


def delete(ctx: Ctx, req: DebateRef) -> None:
    """The host only, never while it runs; one audit row (design 12 section 8)."""
    created_by, status = _locked(ctx, req.debate_id)
    ctx.require_host(created_by)
    if status in LIVE:
        raise ApiError("DEBATE_STATE_CONFLICT", {"status": status})
    ctx.conn.execute("DELETE FROM agents_debate.debates WHERE id = %s", (req.debate_id,))
    ctx.conn.execute(
        "INSERT INTO agents_debate.audit_log (tenant, actor_user_id, action, target, detail,"
        " request_id) VALUES (%s, %s, 'debate.deleted', %s, '{\"actor_kind\": \"user\"}', %s)",
        (ctx.workspace, ctx.user_id, str(req.debate_id), ctx.request_id),
    )
