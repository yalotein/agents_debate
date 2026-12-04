"""One held debate: the engine built from its stored rows, one transaction per speech.

Design 10 section 5. Each accepted speech is committed in one transaction: the fenced ``seq``
statement, the accept-once update on its turn, the ``speech.accepted`` event and the engine
snapshot (``engine_state``). A reclaimed debate starts the engine from that snapshot at the
moderator; a turn its dead runner had open is expired with ``RUNNER_LOST``. A write that fails
for the store's sake is tried again every 5 s without asking the model again (B17): the commit
six times, then one write that stores what was produced and pauses the debate with
``store_unavailable``. Each of them asks a lease that still lives (I-087), so all of them run
inside the lease, more than 28 s of which is left when an outage begins: an outage that outlasts
it leaves the debate as a crash leaves it, and the next claim asks the seat again. A write the
store refuses for good (a CHECK) ends the debate ``failed`` with ``store_rejected``. A runner
silent for longer than one lease gives the debate up the same way. A stop or a lost lease kills
the turn's CLI child through the debate's cancel event, which nothing clears (NEW-022). At each
turn boundary the seat gets every intervention waiting for it, in order; they
are marked delivered in the transaction that stores the speech carrying them, and the ones still
waiting when the debate ends are dropped. The run's deadline (``max_duration_minutes``, pauses
not counted) and a pause that went on too long (``pause_limit``) end the rounds at the judge with
that reason.
A ``connected`` or ``human`` seat's turn opens ``pending`` and is offered to its holder; the
runner waits on its row (``seats.offer``) and accepts the submitted text in the same
transaction as any other speech: the accept transaction is ``accepted.py``, and how a
debate ends is ``ending.py``.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

import psycopg

from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.engine.graph import DebateGraph, graph_step_limit
from agents_debate.providers.offered import OFFERED_KINDS, OfferedProvider
from agents_debate.utils.display import suppress_debate_content_output

from . import accepted, ending, seats as seating, store
from .store import OPEN, Claim, LeaseLost, restore

logger = logging.getLogger(__name__)

POLL_SECONDS = 2.0  # how soon a stop or a lost lease reaches the turn in flight
HEARTBEAT_SECONDS = 15.0
#: B17 inside one lease (I-087, ruling F102): a write every ``STORE_GAP`` seconds from the first
#: failure on, the commit ``STORE_TRIES`` times and then the pause, each only while the lease
#: lives. A lease has more than 28 s left when an outage begins (one lease, less a heartbeat and
#: a poll at most), so the pause writes start at 25 s, and an outage that ends more than one gap
#: before the lease runs out is caught by a write that lands; one that ends within a gap of it,
#: or after it, is left as a crash leaves it.
STORE_TRIES, STORE_GAP = 6, 5.0
MAX_DURATION_MINUTES = 120


class Abandoned(Exception):
    """The lease is lost or the runner shuts down: leave the debate as it is stored."""


class Driver:
    """Runs one claimed debate to its end, a pause, a stop, or the loss of its lease."""

    def __init__(self, claim: Claim, shutdown: threading.Event):
        self.claim = claim
        self.shutdown = shutdown
        self.cancel = threading.Event()  # never cleared: a stop cannot be lost (NEW-022)
        self.abandoned = threading.Event()
        self.done = threading.Event()
        self.stopping = False
        self.engine: Optional[DebateGraph] = None
        self.notes: dict[str, list] = {}  # seat name -> interventions waiting for its turn
        self.deadline: tuple[datetime, str] = (datetime.max.replace(tzinfo=timezone.utc), "")
        self.turn: Optional[dict] = None  # the open turn, for an offered seat's wait
        self.web_search = True
        self.letters: dict[str, str] = {}  # seat letter -> seat id, for the ledger rows
        self.logged = 0  # ledger entries already stored

    # -- store -------------------------------------------------------------------------------

    def persist(self, work: Callable[[psycopg.Connection, Optional[str]], Any]) -> bool:
        """Commit ``work`` (B17): one write every ``STORE_GAP`` seconds from the first failure on,
        the commit ``STORE_TRIES`` times and then the pause (``work`` stores what was produced
        and pauses the debate), until one lands; the result says whether it was the commit. Each
        write keeps to that clock, a try that took its time to be refused costs the next its
        wait, because none of them outlives the lease: one that finds it run out is ``LeaseLost``,
        like any other (I-087)."""
        tries = 0
        while True:
            pause = None if tries < STORE_TRIES else "store_unavailable"
            started = time.monotonic()
            try:
                with store.held(self.claim) as conn:
                    work(conn, pause)
                return pause is None
            except psycopg.OperationalError as exc:
                logger.warning("store write failed, trying again: %s", type(exc).__name__)
            if self.abandoned.wait(max(0.0, STORE_GAP - (time.monotonic() - started))):
                raise Abandoned
            tries += 1

    def load(self) -> tuple[dict, list[dict], Optional[dict]]:
        with store.held(self.claim) as conn:
            cur = conn.cursor(row_factory=psycopg.rows.dict_row)
            row = cur.execute(
                "SELECT topic, brief, language, config, round, engine_state, status_reason"
                " FROM agents_debate.debates WHERE id = %s",
                (self.claim.debate_id,),
            ).fetchone()
            assert row is not None
            minutes = ((row["config"] or {}).get("limits") or {}).get("max_duration_minutes")
            deadline = cur.execute(  # set once at the first claim; a resume moves it
                "UPDATE agents_debate.debates SET deadline_at = coalesce(deadline_at,"
                " started_at + make_interval(mins => %s)) WHERE id = %s RETURNING deadline_at",
                (minutes or MAX_DURATION_MINUTES, self.claim.debate_id),
            ).fetchone()
            assert deadline is not None
            if row["status_reason"] == "pause_limit":  # paused too long: end it at the judge
                self.deadline = (datetime.now(timezone.utc), "pause_limit")
            else:
                self.deadline = (deadline["deadline_at"], "time_limit")
            seats = cur.execute(
                "SELECT id::text, name, stance, role, kind, model, rules, agent_id"
                " FROM agents_debate.seats"
                " WHERE debate_id = %s ORDER BY position",
                (self.claim.debate_id,),
            ).fetchall()
            recalled = cur.execute(  # what start recalled for the opening (B22)
                "SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                " AND type = 'memory.recalled' ORDER BY seq DESC LIMIT 1",
                (self.claim.debate_id,),
            ).fetchone()
            row["recalled"] = recalled and recalled["payload"]
            store.expire_lost_turns(conn, self.claim.debate_id)
        return row, seats, row["engine_state"]

    # -- watch: stop, lease, heartbeat ----------------------------------------------------------

    def abandon(self) -> None:
        self.abandoned.set()
        self.cancel.set()
        if self.engine is not None:
            self.engine.stop_all_providers()  # kills the child's process group

    def watch(self) -> None:
        renewed = time.monotonic()
        while not self.done.wait(POLL_SECONDS):
            if self.shutdown.is_set():
                self.abandon()
                return
            try:
                with store.held(self.claim) as conn:
                    row = conn.execute(
                        "SELECT stop_requested_at IS NOT NULL FROM agents_debate.debates"
                        " WHERE id = %s",
                        (self.claim.debate_id,),
                    ).fetchone()
                    if time.monotonic() - renewed >= HEARTBEAT_SECONDS:
                        store.renew(conn, self.claim)  # no row once the lease ran out: LeaseLost
                        renewed = time.monotonic()
            except LeaseLost:
                self.abandon()
                return
            except psycopg.OperationalError:
                continue  # the next write decides; a renew that fails is no reason to stop
            if row and row[0] and not self.stopping:
                self.request_stop()

    def request_stop(self) -> None:
        self.stopping = True
        self.cancel.set()
        if self.engine is not None:
            self.engine.stop.set()  # the nodes end the rounds; the cancel above kills the child

    # -- run -----------------------------------------------------------------------------------

    def run(self) -> None:
        """The debate in this thread. A runner's stdout is the journal, or the service's own log
        under ``serve --with-runner``: the engine's transcript and verdict lines, written for a
        CLI host, stay off it (ADENG-2)."""
        with suppress_debate_content_output():
            self._run()

    def _run(self) -> None:
        watcher = threading.Thread(target=self.watch, daemon=True)
        watcher.start()  # renews the lease from the claim on: set-up may probe a CLI for 60 s
        try:
            row, seats, stored = self.load()
            kind, judge_seat = seating.judge_kind(seats)
            engine = DebateGraph(provider_type=kind)
            engine.judge_seat = judge_seat
            # The judge takes its own seat's model, not the shared config's (it has none):
            # before, the judge CLI started with none while the result named the seat's (ADENG-1).
            engine.setup(seating.debate_config(row, seats), judge_model=seating.judge_model(seats))
            self.web_search = bool((row["config"] or {}).get("web_search", True))
            seating.bind_remotes(self, engine, seats)
            seating.give_recall(engine, seats, row["recalled"], row["language"])
            providers = [getattr(a, "provider", None) for a in engine.agents.values()]
            for provider in [*providers, engine.judge_provider]:
                process = getattr(provider, "_process", None)
                if process is not None:
                    process.cancel = self.cancel
                if isinstance(provider, OfferedProvider):  # its turn waits on its row
                    provider.offer = lambda k, i, p: seating.offer(self, k, i, p)
            self.engine = engine
            if self.stopping:  # a stop seen during set-up
                engine.stop.set()
            if self.abandoned.is_set():
                raise Abandoned
            engine.room = lambda seat: self.notes.pop(seat, [])
            self._steps(engine, {s["name"]: s for s in seats}, stored)
        except (Abandoned, LeaseLost):
            pass
        except (psycopg.IntegrityError, psycopg.DataError) as exc:  # refused on every retry
            # the type only: the error's detail can quote the debate's text
            logger.error("debate %s refused by the store: %s", self.claim.debate_id,
                         type(exc).__name__)  # fmt: skip
            self._fail()
        except Exception:  # dropped as is: its lease runs out, and three reclaims end it (B11)
            logger.exception("debate %s dropped", self.claim.debate_id)
        finally:
            self.done.set()
            if self.engine is not None:
                self.engine.stop_all_providers()
        if self.shutdown.is_set() and not self.stopping:
            self._requeue()

    def _fail(self) -> None:
        """End the debate ``failed`` at once rather than leave it to three reclaims (W5-01)."""
        try:
            with store.held(self.claim) as conn:
                ending.end(conn, self.claim, "failed", "store_rejected")
        except (LeaseLost, psycopg.Error) as exc:
            logger.warning("debate %s not ended: %s", self.claim.debate_id, type(exc).__name__)

    def _requeue(self) -> None:
        """SIGTERM: the debate goes back to the queue; that is not a reclaim (design 10)."""
        try:
            with store.held(self.claim) as conn:
                store.expire_lost_turns(conn, self.claim.debate_id)
                store.release(
                    conn, self.claim, "CASE WHEN status = 'running' THEN 'queued' ELSE status END"
                )
        except (LeaseLost, psycopg.OperationalError):
            pass  # the lease runs out and another runner reclaims it

    def _steps(self, engine: DebateGraph, seats: dict, stored: Any) -> None:
        state: Any
        if stored:
            state = restore(stored)
        else:
            config = engine.config
            assert config is not None
            state = create_initial_state(
                topic=config.topic,
                agents=[a.model_dump() for a in config.agents],
                config=config.model_dump(),
            )
            state["config"]["termination"] = config.termination.model_dump()
        self.letters = {a["letter"]: seats[n]["id"] for n, a in state["agents"].items()
                        if a.get("letter")}  # fmt: skip
        self.logged = len(state.setdefault("ledger", []))
        termination = state["config"]["termination"]
        termination["deadline_at"] = self.deadline[0].isoformat()
        termination["deadline_reason"] = self.deadline[1]
        turn: Optional[dict] = None
        node = None
        limit = graph_step_limit(len(engine.agents), int(termination.get("max_rounds", 5)))
        stream = engine.graph.stream(
            state,
            config={"configurable": {"thread_id": engine.thread_id}, "recursion_limit": limit},
            stream_mode=["updates", "values"],
        )
        for mode, chunk in stream:
            if mode == "updates":
                node = next(iter(chunk), None)
                continue
            if self.abandoned.is_set():
                raise Abandoned
            before, state = state, chunk
            if turn is not None and node and node.startswith("agent_"):
                spoken, new = turn, state["messages"][len(before["messages"]) :]
                after: dict = {}  # what the accept transaction read of the debate's row
                paused = not self.persist(
                    lambda conn, r: after.update(
                        deadline_at=accepted.speech(
                            conn, self.claim, spoken, new, state, r, self.logged, self.letters
                        )
                    )
                )
                self.logged = len(state.get("ledger") or [])
                if paused:
                    return  # paused: the stored snapshot is where the next runner starts
                turn = None
                # Before the moderator's next chunk, not after it (ADFIX-2-4): its first act tests
                # the time limit on the engine's copy, which a resume during this turn left behind.
                self._current_deadline(state, after.get("deadline_at"))
            ended = state["termination_status"].get("should_terminate")
            if node == "moderator" and not ended:
                turn = {"seat": state["current_speaker"], "round": state["current_round"]}
                turn["seat_id"] = seats[turn["seat"]]["id"]
                turn["offered"] = seats[turn["seat"]]["kind"] in OFFERED_KINDS
                turn["stage"] = _stage(state)
                opened: dict = {}
                if not self.persist(lambda conn, r: opened.update(self._open(conn, turn, r))):
                    return
                if opened.get("paused"):
                    return
                turn["id"] = opened["id"]
                self._current_deadline(state, opened.get("deadline_at"))
                self.turn = turn
        self.persist(
            lambda conn, _r: ending.finish(conn, self.claim, state, self.logged, self.letters)
        )

    def _open(self, conn: psycopg.Connection, turn: dict, pause: Optional[str]) -> dict:
        """A turn boundary: a pause lets go of the debate; otherwise the seat's turn opens. Safe
        to run again after a commit whose answer was lost (W5-04): the stored round and the
        open turn say what already happened."""
        if pause:
            store.pause(conn, self.claim, pause)
            return {"paused": True}
        # Read under the row lock (ADENG-5). Unlocked, a resume could commit between this read of
        # "paused" and the release below: it found the lease still held, so it set the debate
        # running, and the release then left it running with no runner and no lease. Locked, one
        # of the two waits: the resume queues what was let go, or the runner opens the turn of the
        # debate that came back to it.
        # The same read carries the row's deadline: a resume during a turn moves it, and _steps
        # hands it to the engine at each boundary (ADENG-26).
        status = conn.execute(
            "SELECT status, round, deadline_at FROM agents_debate.debates WHERE id = %s FOR UPDATE",
            (self.claim.debate_id,),
        ).fetchone()
        assert status is not None
        if status[0] == "paused":
            store.release(conn, self.claim)
            return {"paused": True}
        c = self.claim
        if turn["round"] > status[1]:
            store.append(conn, c, "round.started", {"stage": turn["stage"]}, round_=turn["round"])
        where = "debate_id = %s AND seat_id = %s AND round = %s AND stage = %s"
        key = (c.debate_id, turn["seat_id"], turn["round"], turn["stage"])
        # An offered turn keeps its row and deadline across a resume; a local one still open was
        # opened under this claim (load() expired the rest), so this is a retry.
        row = conn.execute(
            f"SELECT id::text, attempt FROM agents_debate.turns WHERE {where}"
            f" AND status IN {OPEN} AND error_code IS NULL",
            key,
        ).fetchone()
        if row is None:
            conn.execute(
                "UPDATE agents_debate.turns SET status = 'expired', error_code = 'RUNNER_LOST'"
                f" WHERE debate_id = %s AND seat_id = %s AND status IN {OPEN}",
                key[:2],
            )
            row = conn.execute(  # an offered seat's turn waits as pending until it is offered
                "INSERT INTO agents_debate.turns (tenant, debate_id, seat_id, round, stage,"
                " attempt, status, claimed_by, claimed_at) SELECT agents_debate.ad_tenant(), %s,"
                " %s, %s, %s, coalesce(max(attempt), 0) + 1, %s, %s, %s FROM agents_debate.turns"
                f" WHERE {where} RETURNING id::text, attempt",
                (*key, *(("pending", None, None) if turn["offered"]
                         else ("claimed", c.runner_id, datetime.now(timezone.utc))), *key),
            ).fetchone()  # fmt: skip
            assert row is not None
            if not turn["offered"]:  # an offered turn is claimed by its holder (turns.next)
                store.append(
                    conn, c, "turn.claimed", {"turn_id": row[0], "stage": turn["stage"],
                                              "attempt": row[1]},
                    round_=turn["round"], seat_id=turn["seat_id"],
                )  # fmt: skip
        conn.execute(
            "UPDATE agents_debate.debates SET current_turn_id = %s, round = %s WHERE id = %s",
            (row[0], turn["round"], c.debate_id),
        )
        waiting = conn.execute(  # posted before this boundary; a question waits for its seat
            "SELECT id::text, display_name, kind, text, target_seat_id IS NOT NULL"
            " FROM agents_debate.interventions"
            " WHERE debate_id = %s AND status = 'queued'"
            " AND (target_seat_id IS NULL OR target_seat_id = %s) ORDER BY event_seq",
            (c.debate_id, turn["seat_id"]),
        ).fetchall()
        self.notes = {
            turn["seat"]: [dict(zip(("id", "sender", "kind", "text", "targeted"), w))
                           for w in waiting]  # fmt: skip
        }
        return {"id": row[0], "deadline_at": status[2]}

    def _current_deadline(self, state: Any, stored: Any) -> None:
        """Hand the engine the row's deadline at this turn boundary (ADENG-26). The engine's
        copy was read once, in load(); a resume during a move of the debate moved the row's by
        the pause's length (``control.resume``), and the engine would have ended the debate
        ``time_limit`` that much early. A pause limit keeps the deadline load() gave it."""
        if self.deadline[1] != "time_limit" or stored is None:
            return
        self.deadline = (stored, "time_limit")
        state["config"]["termination"]["deadline_at"] = stored.isoformat()


def _stage(state: dict) -> str:
    return str(DebateStage(state["current_stage"]).value)
