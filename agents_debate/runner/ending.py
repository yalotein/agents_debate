"""The end of a held debate: the result once, ``result.ready`` and ``debate.completed``, then the
ended status and the lease let go (design 10 section 5).

Both run inside the runner's transaction (``store.held``), which ``drive.Driver`` opens: a
debate that ran to its last round, a time or pause limit, a stop, or a write the store refused.
"""

from __future__ import annotations

from typing import Any

import psycopg

from agents_debate.engine.judge import judge_model_of, synthesis_of
from agents_debate.service.results import compose

from . import ledger as booked, store
from .store import Claim, snapshot

END_REASON = {"stopped": "stopped_by_host", "all_muted": "all_seats_muted"}


def end(
    conn: psycopg.Connection, claim: Claim, status: str, reason: str, state: Any = None
) -> None:
    """``debate.completed``, then the ended status (the gate takes no event after it), then
    the lease let go. Without ``state`` the stored round and snapshot stay."""
    row = conn.execute(
        "SELECT coalesce(%s, round), floor(extract(epoch FROM now() - started_at))::int"
        " FROM agents_debate.debates WHERE id = %s",
        (state and state["current_round"], claim.debate_id),
    ).fetchone()
    assert row is not None
    store.append(conn, claim, "debate.completed", {"status": status, "reason": reason,
                     "rounds": row[0], "duration_s": row[1]}, round_=row[0])  # fmt: skip
    conn.execute(
        "UPDATE agents_debate.debates SET status = %s, status_reason = %s, ended_at = now(),"
        " round = %s, engine_state = coalesce(%s::jsonb, engine_state) WHERE id = %s",
        (status, reason, row[0], state and snapshot(state), claim.debate_id),
    )
    store.release(conn, claim)


def finish(
    conn: psycopg.Connection, claim: Claim, state: dict, logged: int, letters: dict[str, str]
) -> None:
    """The end of a run that reached the judge: the interventions still waiting are dropped,
    the ledger's close is stored, the result is written once, then ``end``. ``logged`` is how
    many ledger entries were stored already; ``letters`` maps a seat's letter to its row."""
    code = state["termination_status"].get("code") or "max_rounds"
    status = "stopped" if code == "stopped" else "completed"
    reason = END_REASON.get(code, code)
    rounds = state["current_round"]
    dropped = conn.execute(
        "UPDATE agents_debate.interventions SET status = 'dropped' WHERE debate_id = %s"
        " AND status = 'queued' RETURNING id::text, event_seq",
        (claim.debate_id,),
    ).fetchall()
    for intervention_id, _seq in sorted(dropped, key=lambda r: r[1]):
        store.append(conn, claim, "intervention.dropped",
                     {"intervention_id": intervention_id, "reason": "ended"})  # fmt: skip
    booked.write(conn, claim, (state.get("ledger") or [])[logged:], letters)  # the close
    # The document is computed from the stored ledger, seats and speeches (row 7.5).
    document, text = compose(
        conn, claim.debate_id, status, reason, synthesis_of(state), rounds, judge_model_of(state)
    )
    conn.execute(
        "INSERT INTO agents_debate.results (debate_id, tenant, document, markdown)"
        " VALUES (%s, agents_debate.ad_tenant(), %s::jsonb, %s) ON CONFLICT DO NOTHING",
        (claim.debate_id, document.model_dump_json(), text),
    )
    store.append(conn, claim, "result.ready", {"status": status}, round_=rounds)
    end(conn, claim, status, reason, state)
