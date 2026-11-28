"""Debate capabilities of Wave 4: create, list, get, update, delete (design 20 section 3.2).

Each function takes a :class:`~agents_debate.service.context.Ctx` whose transaction already
passed the workspace gate, so row-level security scopes every statement to one workspace.
A debate is a draft until ``debates.start`` queues it for a runner. A ``connected`` or ``a2a``
seat names a registered agent of that kind in the workspace (an ``a2a`` seat is shown as
``external``, with the host its turns go to); a ``human`` seat is held by its creator until
``seats.assign`` gives it to someone else, and keeps its holder through ``debates.update`` while
its name stays. The shapes of the requests and of what a debate reads as are in
``debate_schema.py``; their names are handed on here, as the service and the tests take them.
"""

from __future__ import annotations

import base64
import binascii
import json
from collections import Counter
from collections.abc import Sequence
from datetime import datetime
from urllib.parse import urlsplit
from uuid import UUID

from ..errors import ApiError
from ..i18n import resolve_debate_language
from . import listed
from .context import Ctx
from .debate_schema import (
    AGENT_KINDS,
    LIVE,
    LOCAL_KINDS,
    CreateRequest,
    Debate,
    DebateFields,
    DebatePage,
    DebateRef,
    ListRequest,
    ListedDebate,
    Seat,
    SeatOut,
    Settings,
    Strict,
    Text,
    UpdateRequest,
    WaitingFor,
    reserved_names,
)

#: The operations, and the shapes of ``debate_schema.py`` the rest of the service and the tests
#: take from here.
__all__ = [
    "AGENT_KINDS", "CreateRequest", "Debate", "DebateFields", "DebatePage", "DebateRef",
    "ListRequest", "ListedDebate", "LOCAL_KINDS", "Seat", "SeatOut", "Strict", "Text",
    "UpdateRequest", "create", "delete", "get", "list_debates", "read", "update",
]  # fmt: skip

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
#: Seats by kind, the judge's included, for the list page (design 32 section 7.3).
KINDS = (
    "(SELECT coalesce(jsonb_object_agg(kind, n), '{}'::jsonb) FROM (SELECT kind, count(*) AS n"
    " FROM agents_debate.seats s WHERE s.debate_id = d.id GROUP BY kind) k)"
)
#: How many running places of the debate's workspace other debates hold: the claim's count
#: (``ad_claim_debate``, migration ``0009_claim_running_cap.sql``), which leaves a queued debate
#: waiting and writes no event. What holds a place is a debate running or paused that a live runner
#: still holds, and the debate itself is left out as the claim leaves out the debate it takes. It
#: rides in the statement that reads the debate (``HELD_PLACES``), so a debate's status and what it
#: waits for are one read of the store (I-088); the list reads none, its rows being summaries.
HELD_PLACES = (
    "(SELECT count(*) FROM agents_debate.debates h WHERE h.tenant = d.tenant AND h.id <> d.id"
    " AND h.status IN ('running', 'paused')"
    " AND h.runner_id IS NOT NULL AND h.lease_until > now())"
)


def _refuse_kinds(seats: list[Seat] | None) -> None:
    """A Codex seat is refused while no live runner offers the kind (design 20: ``codex`` is
    refused with ``NO_RUNNER_FOR_KIND`` unless a runner offers it). A runner offers it only where
    ``AD_ENABLE_CODEX=1`` is set and its Codex read canary printed REFUSED on its host (D6,
    rulings F35 and F98), and that verdict is the runner's: the service reads it as the doctor
    does, from the kinds the live runners publish, because it holds no agent CLI login and asks
    no CLI (design 10). ``AD_ENABLE_CODEX`` in the service's own environment opens nothing here
    (TRUTH-1, CRITIC-2: with it set, the API once queued a debate that no runner ever claimed)."""
    from . import doctor

    if any(seat.kind == "codex" for seat in seats or ()) and not doctor.kind_offered("codex"):
        raise ApiError("NO_RUNNER_FOR_KIND", {"kind": "codex"})


def _refuse_reserved(seats: Sequence[Seat]) -> None:
    """A seat takes no name the engine writes its own lines under (ADENG-6): the engine would
    read its own notes as the seat's speeches. The refusal names the seat's place, before a
    seat is written (ADFIX-5: every path used to answer the whole roster, ``invalid``)."""
    if taken := reserved_names(seats):
        raise ApiError("VALIDATION_ERROR", {"fields": taken})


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


def _waiting_for(status: str, held: int) -> WaitingFor | None:
    """What a debate in ``status`` waits for, given how many of its workspace's running places
    other debates hold: nothing unless it is queued; the workspace's cap while they hold all
    ``control.RUNNING_LIMIT`` of them, else a runner."""
    from .control import RUNNING_LIMIT  # control reads debates back: not at the top

    if status != "queued":
        return None
    return "workspace_running_cap" if held >= RUNNING_LIMIT else "runner"


def read(ctx: Ctx, debate_id: UUID) -> Debate:
    row = ctx.conn.execute(
        f"SELECT {COLUMNS}, {HELD_PLACES} FROM agents_debate.debates d WHERE d.id = %s",
        (debate_id,),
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
        waiting_for=_waiting_for(status, row[18]),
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
    _refuse_reserved(req.seats)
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
        _refuse_reserved(req.seats)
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
