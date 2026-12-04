"""Start, pause, resume and stop (design 10 section 6; design 20 section 3.2).

Each is a compare-and-set on ``debates.status`` under the debate's row lock: the update names
the status it expects, and the loser of a race gets ``DEBATE_STATE_CONFLICT`` with the status
the debate is in and leaves no event. Only a host may do any of them. The runner acts on the
row: a pause takes effect at the next turn boundary; a stop of a running debate a runner holds
sets ``stop_requested_at`` and the runner kills the turn in flight; a stop of a paused debate,
or of one nobody holds, ends it here, and the runner's gate then refuses its writes.
"""

from __future__ import annotations

from uuid import UUID

from pydantic import Field, ValidationError

from ..core.config import MAX_AGENTS
from ..errors import ApiError
from .context import Ctx
from .debates import LOCAL_KINDS, Debate, DebateRef, Text, _append_event, _refuse_unheld, read
from .debate_schema import reserved_names
from .results import compose

HELD = "runner_id IS NOT NULL AND lease_until > now()"  # a live runner holds the debate
#: A workspace keeps at most this many debates queued for a runner (design 10 section 6, size limits).
QUEUE_LIMIT = 10
#: ...and at most this many running at once. No route raises anything for it: the store's claim
#: keeps it (``ad_claim_debate``, migration ``0009_claim_running_cap.sql``) and leaves a queued
#: debate of a workspace at its cap waiting. What counts is a debate a live runner still holds,
#: running or paused until the pause lands. The number is written here beside the queue's, as the
#: design names the two together; the migration's body carries the same digit, since a migration
#: is plain SQL, and ``tests/store/test_claim_cap.py`` holds the claim to this one.
RUNNING_LIMIT = 2
#: The engine's names for two of the request's texts.
_TEXTS = {"description": "brief", "topic": "topic"}


class ControlRequest(DebateRef):
    note: Text = Field("", max_length=500)
    idempotency_key: str | None = Field(None, min_length=1, max_length=128)


def _lock(
    ctx: Ctx, debate_id: UUID, expect: tuple[str, ...], key: str | None = None
) -> tuple[str, bool] | None:
    """The host's turn at a debate in one of ``expect``: ``(status, held by a runner)``, or
    None when this account's control event already carries ``key``: a repeat, to be answered
    with the debate as it is (checked under the row lock, so two copies of one request cannot
    both act; stored, so it holds after a restart)."""
    row = ctx.conn.execute(
        f"SELECT created_by, status, stop_requested_at IS NOT NULL, {HELD}"
        " FROM agents_debate.debates WHERE id = %s FOR UPDATE",
        (debate_id,),
    ).fetchone()
    if row is None:
        raise ApiError("NOT_FOUND", {"object": "debate"})
    ctx.require_host(row[0])
    if (
        key
        and ctx.conn.execute(
            "SELECT 1 FROM agents_debate.events WHERE debate_id = %s AND type LIKE 'control.%%'"
            " AND actor_id = %s AND payload->>'idempotency_key' = %s",
            (debate_id, ctx.user_id, key),
        ).fetchone()
    ):
        return None
    if row[1] not in expect or row[2]:  # a stop already asked for wins over anything later
        raise ApiError("DEBATE_STATE_CONFLICT", {"status": row[1]})
    return row[1], row[3]


def _set(ctx: Ctx, debate_id: UUID, status: str, sets: str) -> None:
    ctx.conn.execute(
        f"UPDATE agents_debate.debates SET {sets} WHERE id = %s AND status = %s",
        (debate_id, status),
    )


def refuse_unrunnable(debate: Debate) -> None:
    """Refuse a draft the runner's engine could not run, before it is queued (I-061). The engine's
    config is built here from what is stored, with the runner's own builder, so start refuses
    exactly what the runner would drop. The answer is ``VALIDATION_ERROR`` whose ``details.fields``
    name the request's field and the limit it broke; a roster within the limits was refused for
    its names, which the engine compares without case. A seat named as the engine names its own
    lines is refused by its place and its name, as create and update refuse it (``reserved``). A
    seat's stored rules are bounded by the store itself, so none is read here."""
    from ..runner.seats import debate_config  # the runner needs the store's driver: not at the top

    if taken := reserved_names(debate.seats):  # the engine refuses them too, naming no seat
        raise ApiError("VALIDATION_ERROR", {"fields": taken})
    debaters = sum(seat.stance != "judge" for seat in debate.seats)
    try:
        debate_config(
            {"topic": debate.topic, "brief": debate.brief, "language": debate.language,
             "config": debate.config or {}},
            [{"name": s.name, "stance": s.stance, "role": s.role, "kind": s.kind,
              "model": s.model, "rules": ""} for s in debate.seats],
        )  # fmt: skip
    except ValidationError as exc:
        fields: list[dict] = []
        for error in exc.errors():
            where = error["loc"][0] if error["loc"] else None
            if isinstance(where, str) and where in _TEXTS:  # a text over the engine's limit for it
                fields.append({"field": _TEXTS[where], "reason": "too_long",
                               "limit": error["ctx"]["max_length"]})  # fmt: skip
            elif debaters > MAX_AGENTS:  # the engine's first rule on a roster is its size
                fields.append({"field": "seats", "reason": "too_many", "limit": MAX_AGENTS})
            else:
                fields.append({"field": "seats", "reason": "invalid"})
        raise ApiError("VALIDATION_ERROR", {"fields": fields}) from None


def check_queue_room(ctx: Ctx) -> None:
    """A start is refused while the workspace already has ``QUEUE_LIMIT`` debates queued, with
    ``WORKSPACE_RUN_LIMIT`` and nothing written (ADSEC-1: the code was in the catalogue and no
    route raised it). The count is taken under a lock every start of the workspace takes, so two
    starts at once cannot both find the last place. ``start`` calls it right before the write
    that queues the draft, so the lock is held for the count and the writes alone: taken at the
    start of the transaction, it was held through recall's and the card check's waits, and a
    second start of the workspace waited on it past ``ad_app``'s 2 s ``lock_timeout`` and read
    ``STORE_UNAVAILABLE`` with nothing wrong (ADFIX-3). The design's other size limit, two
    debates running at once (``RUNNING_LIMIT``), is the claim's and is kept there
    (``ad_claim_debate``, migration ``0009_claim_running_cap.sql``), under a lock of its own, one
    every claim holds for its whole call: neither limit waits on the other's.
    """
    assert ctx.workspace is not None
    ctx.conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (ctx.workspace,))
    (queued,) = ctx.conn.execute(
        "SELECT count(*) FROM agents_debate.debates WHERE status = 'queued'"
    ).fetchone()
    if queued >= QUEUE_LIMIT:
        raise ApiError("WORKSPACE_RUN_LIMIT", {"queued": queued, "limit": QUEUE_LIMIT})


def start(ctx: Ctx, req: DebateRef) -> Debate:
    """A draft joins the queue; a runner that offers every local kind of its seats, and
    ``a2a`` when it has one, claims it. A draft the engine could not run, or that holds a seat
    nobody has taken, is refused before recall runs and before anything is written. One whose
    workspace has no room in its queue is refused after recall and the card check, right before
    the queue's write (``check_queue_room``): its lock is not held through a wait (ADFIX-3).
    Recall runs first, with the host's bearer (B22): its 5 s and the card check's 5 s are two
    idle gaps of the row lock's transaction, not one."""
    from .recall import recall

    _lock(ctx, req.debate_id, ("draft",))
    debate = read(ctx, req.debate_id)
    seats = debate.seats
    _refuse_unheld(seats)
    refuse_unrunnable(debate)
    parent_id = debate.from_debate_id
    parent = _parent(ctx, parent_id) if parent_id else None
    recalled = recall(ctx, str(req.debate_id), debate.topic, debate.language or "en", parent)
    if parent_id is not None:  # what the parent published and left open (B8)
        recalled["carried"] = _carried(ctx, parent_id)
    share = bool(((debate.config or {}).get("memory") or {}).get("share_with_remote"))
    remote = any(s.kind == "a2a" for s in seats)
    recalled["shared_with_remote"] = share and remote and bool(recalled["lines"])
    _check_remote(ctx, {s.agent_id for s in seats if s.kind == "a2a"})
    check_queue_room(ctx)  # after the waits above, before the first write (ADFIX-3)
    kinds = sorted({s.kind for s in seats if s.kind in (*LOCAL_KINDS, "a2a")})
    ctx.conn.execute(
        "UPDATE agents_debate.debates SET status = 'queued', queued_at = now(), local_kinds = %s"
        " WHERE id = %s AND status = 'draft'",
        (kinds, req.debate_id),
    )
    _append_event(ctx, req.debate_id, "memory.recalled", recalled)
    if share and remote:  # design 12 section 8: sharing with remote seats is a workspace act
        ctx.conn.execute(
            "INSERT INTO agents_debate.audit_log (tenant, actor_user_id, action, target, detail,"
            " request_id) VALUES (%s, %s, 'memory.share_with_remote_enabled', %s,"
            ' \'{"actor_kind": "user"}\', %s)',
            (ctx.workspace, ctx.user_id, str(req.debate_id), ctx.request_id),
        )
    _append_event(ctx, req.debate_id, "debate.queued", {})
    return read(ctx, req.debate_id)


def _parent(ctx: Ctx, debate_id: UUID) -> dict[str, str | None]:
    """A follow-up's parent as recall names it: its own topic and end date, whether or not memory
    lists it."""
    row = ctx.conn.execute(
        "SELECT topic, ended_at FROM agents_debate.debates WHERE id = %s", (debate_id,)
    ).fetchone()
    topic, ended = row if row else ("", None)
    return {"id": str(debate_id), "title": topic, "last_activity": ended and ended.isoformat()}


def _carried(ctx: Ctx, debate_id: UUID) -> list[dict[str, str]]:
    """What the parent published and left open (B8); nothing when it stored no result."""
    from .recall import carried
    from .results import get

    try:
        return carried(get(ctx, DebateRef(debate_id=debate_id)))
    except ApiError as exc:
        if exc.code != "RESULT_NOT_READY":
            raise
        return []


def _check_remote(ctx: Ctx, agent_ids: set) -> None:
    """Each a2a agent passed its probe and still serves the card it was pinned with (B23): the
    cards are fetched again now, all at once, so the row lock waits at most 5 s of wall-clock
    time (lookup included), well inside the role's 10 s idle-in-transaction limit. A changed
    card makes its agent
    ``unverified`` (stored in a transaction of its own, which this refusal does not undo)."""
    from concurrent.futures import ThreadPoolExecutor

    from .. import db
    from .agents import pinned_card

    def card(url: str) -> dict | ApiError:
        try:
            return pinned_card(url)
        except ApiError as exc:
            return exc

    if not agent_ids:
        return
    rows = ctx.conn.execute(
        "SELECT id, status, card_url, card_sha256 FROM agents_debate.agents WHERE id = ANY(%s)",
        (list(agent_ids),),
    ).fetchall()
    if len(rows) != len(agent_ids) or any(row[1] != "healthy" for row in rows):
        raise ApiError("AGENT_NOT_VERIFIED", {"reason": "not_checked"})
    with ThreadPoolExecutor(max_workers=len(rows)) as pool:  # one batch: at most 9 seats
        found = list(pool.map(card, [row[2] for row in rows]))
    for result in found:
        if isinstance(result, ApiError):
            raise result
    changed = [row[0] for row, new in zip(rows, found)
               if isinstance(new, dict) and new["card_sha256"] != row[3]]  # fmt: skip
    if changed:
        assert ctx.workspace is not None
        with db.tenant(ctx.workspace, ctx.user_id) as (conn, _):
            conn.execute(
                "UPDATE agents_debate.agents SET status = 'unverified',"
                " last_error_code = 'AGENT_NOT_VERIFIED' WHERE id = ANY(%s)",
                (changed,),
            )
        raise ApiError("AGENT_NOT_VERIFIED", {"reason": "card_changed"})


def _said(req: ControlRequest) -> dict:
    """A control event's payload: who, the note, and the key that makes a repeat do nothing."""
    key = {"idempotency_key": req.idempotency_key} if req.idempotency_key else {}
    return {"by": "user", "note": req.note, **key}


def pause(ctx: Ctx, req: ControlRequest) -> Debate:
    got = _lock(ctx, req.debate_id, ("queued", "running"), req.idempotency_key)
    if got is None:
        return read(ctx, req.debate_id)
    status, _ = got
    _set(ctx, req.debate_id, status, "status = 'paused', status_reason = NULL, paused_at = now()")
    _append_event(ctx, req.debate_id, "control.paused", _said(req))
    return read(ctx, req.debate_id)


def resume(ctx: Ctx, req: ControlRequest) -> Debate:
    """Back to the runner that still holds it, else to the queue, which must have room as it
    must for a start (the paused debate is not counted); the pause does not count against the
    run's duration."""
    got = _lock(ctx, req.debate_id, ("paused",), req.idempotency_key)
    if got is None:
        return read(ctx, req.debate_id)
    if not got[1]:  # back to the queue: the limit a start meets (CRITIC-4)
        check_queue_room(ctx)
    _set(
        ctx, req.debate_id, "paused",
        f"status = CASE WHEN {HELD} THEN 'running' ELSE 'queued' END, status_reason = NULL,"
        " queued_at = now(), deadline_at = deadline_at + (now() - paused_at), paused_at = NULL",
    )  # fmt: skip
    _append_event(ctx, req.debate_id, "control.resumed", _said(req))
    return read(ctx, req.debate_id)


def stop(ctx: Ctx, req: ControlRequest) -> Debate:
    """Destructive. A running debate a runner holds is ended by its runner within seconds; any
    other ends now, with what is stored and no synthesis. A paused one opens no further turn, so
    waiting for its runner could leave it paused with a stop nobody acts on (W5-03)."""
    got = _lock(ctx, req.debate_id, ("queued", "running", "paused"), req.idempotency_key)
    if got is None:
        return read(ctx, req.debate_id)
    status, held = got
    _set(ctx, req.debate_id, status, "stop_requested_at = now()")
    _append_event(ctx, req.debate_id, "control.stop_requested", _said(req))
    if not held or status == "paused":
        end(ctx, req.debate_id)
    return read(ctx, req.debate_id)


def end(ctx: Ctx, debate_id: UUID) -> None:
    """The debate ends ``stopped``; its open turns are canceled, its waiting interventions
    dropped, its ledger closed as the judge node closes it (W7-08), and its result (no
    synthesis, reason ``STOPPED``, every computed section from the stored ledger and speeches)
    written, all in this transaction and with no runner lease: no runner will ever finish it
    (NEW-141)."""
    from ..engine.judge import no_synthesis

    row = ctx.conn.execute(
        "UPDATE agents_debate.debates SET status = 'stopped', status_reason = 'stopped_by_host',"
        " ended_at = now(), paused_at = NULL WHERE id = %s"
        " RETURNING round, floor(extract(epoch FROM now() - coalesce(started_at, now())))::int",
        (debate_id,),
    ).fetchone()
    # The judge node never runs for it: close its ledger the same way first (W7-08).
    ctx.conn.execute("SELECT agents_debate.ad_close_stopped_ledger(%s)", (debate_id,))
    document, text = compose(  # no judge was started: the method names no model of one
        ctx.conn,
        debate_id,
        "stopped",
        "stopped_by_host",
        no_synthesis("STOPPED"),
        row[0],
        judge_model=None,
    )
    ctx.conn.execute(
        "SELECT agents_debate.ad_stopped_result(%s, %s::jsonb, %s)",
        (debate_id, document.model_dump_json(), text),
    )
    ctx.conn.execute(  # nobody may take or answer a turn of an ended debate
        "UPDATE agents_debate.turns SET status = 'canceled' WHERE debate_id = %s"
        " AND status IN ('pending', 'offered', 'claimed', 'submitted')",
        (debate_id,),
    )
    dropped = ctx.conn.execute(
        "UPDATE agents_debate.interventions SET status = 'dropped' WHERE debate_id = %s"
        " AND status = 'queued' RETURNING id::text, event_seq",
        (debate_id,),
    ).fetchall()
    for intervention_id, _seq in sorted(dropped, key=lambda r: r[1]):
        _append_event(ctx, debate_id, "intervention.dropped",
                      {"intervention_id": intervention_id, "reason": "ended"})  # fmt: skip
    _append_event(ctx, debate_id, "result.ready", {"status": "stopped"})
    _append_event(
        ctx, debate_id, "debate.completed",
        {"status": "stopped", "reason": "stopped_by_host", "rounds": row[0], "duration_s": row[1]},
    )  # fmt: skip
