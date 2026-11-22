"""What the runner builds from the stored seats, and how an offered seat's turn waits.

A ``connected`` or ``human`` seat is answered from outside (design 11 sections 2 and 9.3): the
turn row becomes ``offered`` with the instruction, the system prompt and a deadline, and a
``turn.offered`` event says so. The holder takes it with ``turns.next`` and answers with
``turns.submit`` or ``turns.decline``; the runner reads the row once a second, in a short
transaction each time, so it holds no database connection and no CLI slot while it waits (E7).
A connected seat nobody claims within 60 s is ``AGENT_OFFLINE``; a person gets the whole
deadline. A turn past its deadline is ``AGENT_TIMEOUT``. A turn already offered or submitted
before a resume is waited on again with its own deadline (B17).
"""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING

import psycopg

from agents_debate.core.config import AgentConfig, DebateConfig, MemoryConfig, TerminationConfig
from agents_debate.providers.base import AgentResult

from . import store
from .store import LeaseLost

if TYPE_CHECKING:
    from .drive import Driver

SPEECH_SECONDS = 180  # a local CLI seat's speech deadline (design 10 section 6)
OFFER_SECONDS = {"connected": 300, "human": 900}  # design 11 section 5
UNCLAIMED_SECONDS = 60
WAIT_SECONDS = 1.0


def debate_config(row: dict, seats: list[dict]) -> DebateConfig:
    """The engine's config from the stored debate; memory stays off in the runner (E5)."""
    settings = row["config"] or {}
    return DebateConfig(
        topic=row["topic"],
        description=row["brief"] or None,
        language=row["language"],
        agents=[
            AgentConfig(
                name=s["name"], stance=s["stance"], role=s["role"], provider=s["kind"],
                model=s["model"], system_rules=s["rules"] or None,
            )
            for s in seats
            if s["stance"] != "judge"
        ],
        termination=TerminationConfig(max_rounds=settings.get("rounds", 5)),
        provider_config={"web_search": settings.get("web_search", True), "timeout": SPEECH_SECONDS},
        memory=MemoryConfig(enabled=False),
    )  # fmt: skip


def judge_kind(seats: list[dict]) -> tuple[str, bool]:
    """The judge's CLI: the judge seat's, else the first local debater's (B19). The flag says a
    judge seat asks for it even when no debater runs a CLI (ruling F20)."""
    judge = [s["kind"] for s in seats if s["stance"] == "judge"]
    local = [s["kind"] for s in seats if s["kind"] in store.LOCAL_KINDS]
    return str((judge or local or ["claude_code"])[0]), bool(judge)


def _result(text: str | None, code: str | None) -> AgentResult:
    if code is None and text:
        return AgentResult(True, text, [], {})
    return AgentResult(False, "", [], {}, error=code or "AGENT_FAILED")


def offer(driver: Driver, kind: str, instruction: str, system_prompt: str) -> AgentResult:
    """Offer the driver's open turn and wait for its holder's answer."""
    turn, claim = driver.turn, driver.claim
    assert turn is not None
    started, offered = time.monotonic(), False
    while True:
        try:
            with store.held(claim) as conn:
                if not offered:
                    row = conn.execute(
                        "UPDATE agents_debate.turns SET status = 'offered', instruction = %s,"
                        " system_prompt = %s, policy = %s::jsonb,"
                        " deadline_at = now() + make_interval(secs => %s)"
                        " WHERE id = %s AND status = 'pending' RETURNING deadline_at",
                        (instruction, system_prompt,
                         json.dumps({"web_search": driver.web_search and kind == "connected"}),
                         OFFER_SECONDS[kind], turn["id"]),
                    ).fetchone()  # fmt: skip
                    if row is not None:  # none: offered before a resume, still waited on
                        store.append(
                            conn, claim, "turn.offered",
                            {"turn_id": turn["id"], "stage": turn["stage"], "kind": kind,
                             "deadline_at": row[0].isoformat()},
                            round_=turn["round"], seat_id=turn["seat_id"],
                        )  # fmt: skip
                    offered = True
                done = _look(conn, turn["id"], kind, time.monotonic() - started)
            if done is not None:
                return done
        except LeaseLost:
            driver.abandon()
            return _result(None, "RUNNER_LOST")
        except psycopg.OperationalError:
            pass  # the next look decides; the holder keeps the text and retries (B17)
        if driver.cancel.wait(WAIT_SECONDS):
            return _result(None, "STOPPED")


def _look(conn: psycopg.Connection, turn_id: str, kind: str, waited: float) -> AgentResult | None:
    row = conn.execute(
        "SELECT status, text, error_code, claimed_at IS NOT NULL, deadline_at < now()"
        " FROM agents_debate.turns WHERE id = %s",
        (turn_id,),
    ).fetchone()
    assert row is not None
    status, text, code, claimed, overdue = row
    if status == "submitted":
        return _result(text, code)
    late = "AGENT_TIMEOUT" if overdue else None
    if not late and kind == "connected" and not claimed and waited > UNCLAIMED_SECONDS:
        late = "AGENT_OFFLINE"
    if late is None:
        return None
    # A submit that lands now is not overwritten, nor a claim that lands after the read above.
    unclaimed = " AND claimed_at IS NULL" if late == "AGENT_OFFLINE" else ""
    closed = conn.execute(
        "UPDATE agents_debate.turns SET error_code = %s WHERE id = %s"
        f" AND status IN ('offered', 'claimed'){unclaimed}",
        (late, turn_id),
    ).rowcount
    return _result(None, late) if closed else None
