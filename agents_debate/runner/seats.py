"""What the runner builds from the stored seats, and how an offered seat's turn waits.

A ``connected`` or ``human`` seat is answered from outside (design 11 sections 2 and 9.3): the
turn row becomes ``offered`` with the instruction, the system prompt and a deadline, and a
``turn.offered`` event says so. The holder takes it with ``turns.next`` and answers with
``turns.submit`` or ``turns.decline``; the runner reads the row once a second, in a short
transaction each time, so it holds no database connection and no CLI slot while it waits (E7).
A connected seat nobody claims within 60 s is ``AGENT_OFFLINE``; a person gets the whole
deadline, unless the seat has no holder any more: its turn fails at once (ADENG-25). A turn
past its deadline is ``AGENT_TIMEOUT``. A turn already offered or submitted
before a resume is waited on again with its own deadline (B17). An ``a2a`` seat's turn is made
by the runner itself, like a local CLI's: ``bind_remotes`` gives its provider the registered
agent and its load caps (section 9.2).
"""

from __future__ import annotations

import json
import logging
import time
from typing import TYPE_CHECKING, Any

import psycopg

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.i18n import tr
from agents_debate.providers.base import AgentResult
from agents_debate.utils.prompt_boundary import GAP_CODES

from . import store
from .store import LeaseLost

if TYPE_CHECKING:
    from .drive import Driver

logger = logging.getLogger(__name__)
SPEECH_SECONDS = 180  # a local CLI seat's speech deadline (design 10 section 6)
OFFER_SECONDS = {"connected": 300, "human": 900}  # design 11 section 5
UNCLAIMED_SECONDS = 60
WAIT_SECONDS = 1.0


def debate_config(row: dict, seats: list[dict]) -> DebateConfig:
    """The engine's config from the stored debate. The runner holds no memory credential (E5):
    recall runs at ``debates.start`` with the host's bearer, and a2a seats get recalled lines
    only when ``memory.share_with_remote`` is on (B22)."""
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
        termination=TerminationConfig(
            max_rounds=settings.get("rounds", 5), early_stop=settings.get("early_stop", True)
        ),
        provider_config={"web_search": settings.get("web_search", True), "timeout": SPEECH_SECONDS},
    )  # fmt: skip


def give_recall(engine: Any, seats: list[dict], recalled: dict | None, lang: str = "en") -> None:
    """The lines start recalled go, fenced, into each debater's opening instruction; an ``a2a``
    seat gets them only when the event says they were shared (``memory.share_with_remote``).

    A still-open line ends with the sentence of its gap code (``gaps`` holds one code a line;
    I-048 a) in the debate's ``lang``: ``prompt.recall.gap_*``, as the block's header and labels
    are worded (design 40, I18N-10). The screen words the code itself."""
    payload = recalled or {}
    lines, codes = payload.get("lines") or [], payload.get("gaps") or []
    shown = [
        f"{line} {tr(f'prompt.recall.gap_{code}', lang)}"
        if index < len(codes) and isinstance(code := codes[index], str) and code in GAP_CODES
        else line
        for index, line in enumerate(lines)
    ]  # fmt: skip
    shared = payload.get("shared_with_remote") is True
    for seat in seats:
        agent = engine.agents.get(seat["name"])
        if shown and agent is not None and (seat["kind"] != "a2a" or shared):
            agent.recalled = "\n".join(shown)


def judge_kind(seats: list[dict]) -> tuple[str, bool]:
    """The judge's CLI: the judge seat's, else the first local debater's (B19). The flag says a
    judge seat asks for it even when no debater runs a CLI (ruling F20)."""
    judge = [s["kind"] for s in seats if s["stance"] == "judge"]
    local = [s["kind"] for s in seats if s["kind"] in store.LOCAL_KINDS]
    return str((judge or local or ["claude_code"])[0]), bool(judge)


def judge_model(seats: list[dict]) -> str | None:
    """The judge seat's own model, which the judge is started with in place of the shared
    config's (the runner's config has none); None with no judge seat, or a judge seat seated
    without one: the judge then takes the CLI's own default (ADENG-1)."""
    return next((s["model"] for s in seats if s["stance"] == "judge"), None)


def bind_remotes(driver: Driver, engine: Any, seats: list[dict]) -> None:
    """Each a2a seat's provider gets its agent, read under the lease with the credential opened
    (design 12 section 2), the open turn, whose id is the A2A message id, and the debate's
    stop. An agent that is gone or not ``healthy`` stays unbound: its turns fail
    ``AGENT_NOT_VERIFIED``; one whose credential this runner's key does not open fails
    ``AGENT_AUTH``."""
    from agents_debate.providers.a2a import A2AProvider

    for seat in seats:
        provider = getattr(engine.agents.get(seat["name"]), "provider", None)
        if not isinstance(provider, A2AProvider):
            continue
        provider.turn = lambda: {**(driver.turn or {}), "debate_id": driver.claim.debate_id}
        provider.cancel = driver.cancel
        with store.held(driver.claim) as conn:
            row = conn.execute(
                "SELECT interface_url, auth_scheme, auth_header, credential_enc, id::text, tenant"
                " FROM agents_debate.agents WHERE id = %s AND kind = 'a2a' AND status = 'healthy'",
                (seat["agent_id"],),
            ).fetchone()
        bind(provider, row, seat["id"])


def bind(provider: Any, row: Any, seat_id: str) -> None:
    """``row``: the agent's interface URL, auth scheme, auth header, sealed credential, id and
    workspace, whose load caps (one turn per agent, calls per workspace) the seat shares."""
    from agents_debate.providers.a2a import A2AError, Remote, slots, unseal

    if row is None:
        return
    try:
        credential = unseal(row[3]) if row[3] is not None else None
    except A2AError as exc:  # another AD_SECRET_KEY than the API sealed with
        logger.warning("a2a seat %s: its credential does not open", seat_id)
        provider.refusal = exc.code
        return
    provider.remote = Remote(row[0], row[1], row[2], credential)
    provider.slots = slots(row[4], row[5])


def _result(text: str | None, code: str | None) -> AgentResult:
    if code is None and text:
        return AgentResult(True, text, [], {})
    return AgentResult(False, "", [], {}, error=code or "AGENT_FAILED")


def offer(driver: Driver, kind: str, instruction: str, system_prompt: str) -> AgentResult:
    """Offer the driver's open turn and wait for its holder's answer. The offer counts as made
    once its commit landed: a refused commit leaves the turn unoffered, and the next round
    offers it again (ADENG-20). A human seat nobody holds any more fails its turn at once
    (ADENG-25)."""
    turn, claim = driver.turn, driver.claim
    assert turn is not None and driver.engine is not None
    # What the instruction told the seat to answer (design 11 4.3), labels and letters only.
    told = json.dumps(getattr(driver.engine.agents.get(turn["seat"]), "last_obligations", []))
    started, offered = time.monotonic(), False
    while True:
        try:
            with store.held(claim) as conn:
                left = _unheld(conn, turn["id"], kind)
                if not offered and not left:
                    row = conn.execute(
                        "UPDATE agents_debate.turns SET status = 'offered', instruction = %s,"
                        " system_prompt = %s, policy = %s::jsonb, obligations = %s::jsonb,"
                        " deadline_at = now() + make_interval(secs => %s)"
                        " WHERE id = %s AND status = 'pending' RETURNING deadline_at",
                        (instruction, system_prompt,
                         json.dumps({"web_search": driver.web_search and kind == "connected"}),
                         told, OFFER_SECONDS[kind], turn["id"]),
                    ).fetchone()  # fmt: skip
                    if row is not None:  # none: offered before a resume, still waited on
                        store.append(
                            conn, claim, "turn.offered",
                            {"turn_id": turn["id"], "stage": turn["stage"], "kind": kind,
                             "deadline_at": row[0].isoformat(),
                             "obligations": json.loads(told)},
                            round_=turn["round"], seat_id=turn["seat_id"],
                        )  # fmt: skip
                done = (
                    _result(None, "AGENT_OFFLINE") if left and _left_turn(conn, turn["id"])
                    else _look(conn, turn["id"], kind, time.monotonic() - started)
                )  # fmt: skip
            offered = True  # the commit landed (ADENG-20)
            if done is not None:
                return done
        except LeaseLost:
            driver.abandon()
            return _result(None, "RUNNER_LOST")
        except psycopg.OperationalError:
            pass  # the next look decides; the holder keeps the text and retries (B17)
        if driver.cancel.wait(WAIT_SECONDS):
            return _result(None, "STOPPED")


def _unheld(conn: psycopg.Connection, turn_id: str, kind: str) -> bool:
    """A human seat's turn nobody can take: its holder left the seat (``seats.assign`` with
    ``release`` clears ``user_id``, and puts a claimed turn back on offer) and nobody claimed
    the turn (ADENG-25). Other kinds have no holder to lose."""
    if kind != "human":
        return False
    row = conn.execute(
        "SELECT s.user_id IS NULL AND t.claimed_at IS NULL FROM agents_debate.turns t"
        " JOIN agents_debate.seats s ON s.id = t.seat_id WHERE t.id = %s",
        (turn_id,),
    ).fetchone()
    assert row is not None  # the turn's row and its seat's
    return bool(row[0])


def _left_turn(conn: psycopg.Connection, turn_id: str) -> bool:
    """Fail the turn of a seat nobody holds, from whichever open state its row is in, as a
    connected turn nobody claimed fails: the row is left ``offered`` with its code, which
    ``turns.next`` therefore cannot claim, and the accept transaction stores the failure. A
    ``pending`` row with the code alone is stored by no one: the accept-once update takes
    ``offered``, ``claimed`` and ``submitted`` rows only, so it raised ``LeaseLost`` and the
    debate ended ``reclaim_limit`` (ADFIX-2-1). False when a holder claimed the turn between
    the read and this write."""
    return bool(
        conn.execute(
            "UPDATE agents_debate.turns SET status = 'offered', error_code = 'AGENT_OFFLINE'"
            " WHERE id = %s AND status IN ('pending', 'offered')"
            " AND error_code IS NULL AND claimed_at IS NULL",
            (turn_id,),
        ).rowcount
    )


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
