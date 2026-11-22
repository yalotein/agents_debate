"""The runner's store: role ``ad_runner`` through ``AD_RUNNER_DSN`` (design 10 section 5).

A runner sees nothing until it holds a lease. :func:`held` opens one transaction whose first
statement is ``ad_set_runner_context(debate, runner, epoch)``, and :func:`append` starts every
event write with the fenced ``seq`` statement, so a runner whose lease was taken writes nothing
(``LeaseLost``). Each transaction takes its own short connection: no connection is held while
a debater thinks, and a broken one is never reused.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Optional

import psycopg

from agents_debate.core.state import AgentStance, DebateStage, MessageRole

LEASE_SECONDS = 45
LOCAL_KINDS = ("claude_code", "codex")
RUNNER_KINDS = (*LOCAL_KINDS, "a2a")  # seats whose turn the runner itself makes


class LeaseLost(Exception):
    """Another runner holds the debate now; write nothing more for it (B11)."""


@dataclass(frozen=True)
class Claim:
    debate_id: str
    runner_id: str
    epoch: int
    resumed: bool


def connect() -> psycopg.Connection:
    dsn = os.environ.get("AD_RUNNER_DSN", "").strip()
    if not dsn:
        raise RuntimeError("AD_RUNNER_DSN is not set")
    return psycopg.connect(dsn, connect_timeout=5, autocommit=True)


def preflight() -> str | None:
    """Check that agents_memory's Postgres database and schema agents_debate are reachable."""
    try:
        with connect() as conn:
            row = conn.execute("SELECT to_regnamespace('agents_debate') IS NOT NULL").fetchone()
    except psycopg.Error:
        return "store_unreachable"
    return None if row and row[0] else "schema_missing"


def seen(runner_id: str, kinds: list[str], version: str, host: str) -> None:
    with connect() as conn:
        conn.execute(
            "SELECT agents_debate.ad_runner_seen(%s, %s, %s, %s)", (runner_id, kinds, version, host)
        )


def claim(runner_id: str, kinds: list[str]) -> Optional[Claim]:
    with connect() as conn:
        row = conn.execute(
            "SELECT claimed_id::text, claimed_epoch, claimed_resumed"
            " FROM agents_debate.ad_claim_debate(%s, %s, %s)",
            (runner_id, kinds, LEASE_SECONDS),
        ).fetchone()
    return Claim(row[0], runner_id, row[1], row[2]) if row else None


@contextmanager
def held(c: Claim) -> Iterator[psycopg.Connection]:
    """One transaction in the debate's workspace, for as long as ``c`` holds the lease."""
    with connect() as conn:
        try:
            with conn.transaction():
                conn.execute(
                    "SELECT agents_debate.ad_set_runner_context(%s, %s, %s)",
                    (c.debate_id, c.runner_id, c.epoch),
                )
                yield conn
        except psycopg.errors.InsufficientPrivilege:
            raise LeaseLost from None


def append(
    conn: psycopg.Connection,
    c: Claim,
    kind: str,
    payload: dict[str, Any],
    *,
    round_: Optional[int] = None,
    seat_id: Optional[str] = None,
) -> int:
    """One stored event; the ``seq`` statement checks the epoch and the status (an ended debate
    takes no more events) and renews the lease."""
    row = conn.execute(
        "UPDATE agents_debate.debates SET next_seq = next_seq + 1,"
        " lease_until = now() + make_interval(secs => %s)"
        " WHERE id = %s AND runner_id = %s AND lease_epoch = %s AND status IN ('running', 'paused')"
        " RETURNING next_seq - 1",
        (LEASE_SECONDS, c.debate_id, c.runner_id, c.epoch),
    ).fetchone()
    if row is None:
        raise LeaseLost
    actor = ("seat", seat_id) if seat_id and kind.startswith("speech.") else ("runner", c.runner_id)
    conn.execute(
        "INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, actor_id,"
        " round, seat_id, payload) VALUES (agents_debate.ad_tenant(), %s, %s, %s, %s, %s, %s,"
        " %s, %s::jsonb)",
        (c.debate_id, row[0], kind, *actor, round_, seat_id, json.dumps(payload)),
    )
    conn.execute("SELECT pg_notify('ad_events', %s)", (c.debate_id,))
    return int(row[0])


def expire_lost_turns(conn: psycopg.Connection, debate_id: str) -> None:
    """Open turns of local CLI and a2a seats died with their runner: RUNNER_LOST, no strike.
    shortcut: an a2a turn is asked again with a new message id, not polled by its remote task
    id (design 10 section 5); store the task id on the turn when a remote's work is costly."""
    conn.execute(
        "UPDATE agents_debate.turns t SET status = 'expired', error_code = 'RUNNER_LOST'"
        " FROM agents_debate.seats s WHERE t.debate_id = %s AND s.id = t.seat_id"
        " AND s.kind = ANY(%s) AND t.status IN ('pending', 'claimed')",
        (debate_id, list(RUNNER_KINDS)),
    )


def release(conn: psycopg.Connection, c: Claim, status_sql: str = "status") -> None:
    """Let go of the debate; ``status_sql`` is the new status expression."""
    conn.execute(
        f"UPDATE agents_debate.debates SET status = {status_sql}, runner_id = NULL,"
        " lease_until = NULL, current_turn_id = NULL WHERE id = %s",
        (c.debate_id,),
    )


def snapshot(state: dict) -> str:
    return json.dumps(state, ensure_ascii=False, default=str)


#: Stages a snapshot from before row 7.3 may hold; both were middle rounds, now rebuttals.
LEGACY_STAGES = {"counter": "rebuttal", "additional": "rebuttal"}


def _stage(value: str) -> DebateStage:
    return DebateStage(LEGACY_STAGES.get(value, value))


def restore(stored: dict) -> dict:
    """The stored snapshot as engine state: the enums back in place (core/state.py). A snapshot
    from before the claim ledger gets its old stages mapped and its seat letters given in seat
    order, as create_initial_state gives them."""
    state = dict(stored)
    state["current_stage"] = _stage(state["current_stage"])
    for index, agent in enumerate(state["agents"].values()):
        agent["stance"] = AgentStance(agent["stance"])
        if "letter" not in agent:
            agent["letter"] = "ABCDEFGH"[index] if index < 8 else None
    for message in state["messages"]:
        message["role"] = MessageRole(message["role"])
        message["stage"] = _stage(message["stage"])
        if message.get("agent_stance"):
            message["agent_stance"] = AgentStance(message["agent_stance"])
    return state
