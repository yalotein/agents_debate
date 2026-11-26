"""One held debate: the engine built from its stored rows, one transaction per speech.

Design 10 section 5. Each accepted speech is committed in one transaction: the fenced ``seq``
statement, the accept-once update on its turn, the ``speech.accepted`` event and the engine
snapshot (``engine_state``). A reclaimed debate starts the engine from that snapshot at the
moderator; a turn its dead runner had open is expired with ``RUNNER_LOST``. A write that fails
for the store's sake is tried again without asking the model again (B17); when the store stays
away the debate is paused with ``store_unavailable``; a write it refuses for good (a CHECK) ends
the debate ``failed`` with ``store_rejected``. A stop or a lost lease kills the turn's
CLI child through the debate's cancel event, which nothing clears (NEW-022). At each turn
boundary the seat gets every intervention waiting for it, in order; they are marked delivered
in the transaction that stores the speech carrying them, and the ones still waiting when the
debate ends are dropped. The run's deadline (``max_duration_minutes``, pauses not counted) and
a pause that went on too long (``pause_limit``) end the rounds at the judge with that reason.
A ``connected`` or ``human`` seat's turn opens ``pending`` and is offered to its holder; the
runner waits on its row (``seats.offer``) and accepts the submitted text in the same
transaction as any other speech.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

import psycopg

from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.engine.graph import DebateGraph, graph_step_limit
from agents_debate.engine.judge import judge_model_of, synthesis_of
from agents_debate.providers.offered import OFFERED_KINDS, OfferedProvider
from agents_debate.service.results import compose
from agents_debate.utils.display import suppress_debate_content_output

from . import ledger as booked, seats as seating, store
from .store import Claim, LeaseLost, restore, snapshot

logger = logging.getLogger(__name__)

POLL_SECONDS = 2.0  # how soon a stop or a lost lease reaches the turn in flight
HEARTBEAT_SECONDS = 15.0
STORE_TRIES, STORE_GAP, PAUSE_GAP = 6, 10.0, 30.0  # B17: 6 tries over about 60 s, then pause
END_REASON = {"stopped": "stopped_by_host", "all_muted": "all_seats_muted"}
MAX_DURATION_MINUTES = 120
OPEN = "('pending', 'offered', 'claimed', 'submitted')"  # the open states of a turn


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
        """Commit ``work`` (B17). After six failed tries ``work`` gets the pause reason, commits
        what was produced and pauses the debate itself; then the result is False."""
        for _ in range(STORE_TRIES):
            try:
                with store.held(self.claim) as conn:
                    work(conn, None)
                return True
            except psycopg.OperationalError as exc:
                logger.warning("store write failed, trying again: %s", type(exc).__name__)
            if self.abandoned.wait(STORE_GAP):
                raise Abandoned
        while True:  # no new turn now: commit what was produced and pause, until it lands
            try:
                with store.held(self.claim) as conn:
                    work(conn, "store_unavailable")
                return False
            except psycopg.OperationalError:
                if self.abandoned.wait(PAUSE_GAP):
                    raise Abandoned from None

    def _pause(self, conn: psycopg.Connection, reason: str) -> None:
        store.append(conn, self.claim, "control.paused", {"by": "system", "reason": reason})
        conn.execute(
            "UPDATE agents_debate.debates SET status = 'paused', status_reason = %s,"
            " paused_at = now() WHERE id = %s",
            (reason, self.claim.debate_id),
        )
        store.release(conn, self.claim)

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
                        conn.execute(
                            "UPDATE agents_debate.debates"
                            " SET lease_until = now() + make_interval(secs => %s) WHERE id = %s",
                            (store.LEASE_SECONDS, self.claim.debate_id),
                        )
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
                self._end(conn, "failed", "store_rejected")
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
                paused = not self.persist(lambda conn, r: self._speech(conn, spoken, new, state, r))
                self.logged = len(state.get("ledger") or [])
                if paused:
                    return  # paused: the stored snapshot is where the next runner starts
                turn = None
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
                self.turn = turn
        self.persist(lambda conn, _r: self._finish(conn, state))

    def _open(self, conn: psycopg.Connection, turn: dict, pause: Optional[str]) -> dict:
        """A turn boundary: a pause lets go of the debate; otherwise the seat's turn opens. Safe
        to run again after a commit whose answer was lost (W5-04): the stored round and the
        open turn say what already happened."""
        if pause:
            self._pause(conn, pause)
            return {"paused": True}
        status = conn.execute(
            "SELECT status, round FROM agents_debate.debates WHERE id = %s",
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
        return {"id": row[0]}

    def _speech(
        self, conn: psycopg.Connection, turn: dict, new: list, state: dict, pause: Optional[str]
    ) -> None:
        """The one accept transaction (design 10 section 5): seq, turn, event, snapshot."""
        mine = [m for m in new if m["agent_name"] == turn["seat"]]
        landed = conn.execute(
            "SELECT speech_seq IS NOT NULL FROM agents_debate.turns WHERE id = %s", (turn["id"],)
        ).fetchone()
        if landed and landed[0]:
            pass  # a retry after a commit whose answer was lost: it is stored (W5-04)
        elif not mine:  # a stop killed the speech: nothing was said
            conn.execute(
                "UPDATE agents_debate.turns SET status = 'canceled'"
                f" WHERE id = %s AND status IN {OPEN}",  # an offered one too: no answer counts
                (turn["id"],),
            )
        else:
            heard = [m["metadata"]["intervention_id"] for m in new
                     if m["metadata"].get("intervention_id")]  # fmt: skip
            self._deliver(conn, turn, heard)
            self._accept(conn, turn, mine[-1], state)
            booked.write(conn, self.claim, (state.get("ledger") or [])[self.logged :], self.letters)
        if pause:
            self._pause(conn, pause)

    def _deliver(self, conn: psycopg.Connection, turn: dict, heard: list[str]) -> None:
        """The interventions this speech's instruction carried, now in the stored transcript."""
        for intervention_id in heard:
            done = conn.execute(
                "UPDATE agents_debate.interventions SET status = 'delivered',"
                " delivered_turn_id = %s WHERE id = %s AND status = 'queued'",
                (turn["id"], intervention_id),
            ).rowcount
            if done:
                store.append(
                    conn, self.claim, "intervention.delivered",
                    {"intervention_id": intervention_id, "turn_id": turn["id"]},
                    round_=turn["round"], seat_id=turn["seat_id"],
                )  # fmt: skip

    def _accept(self, conn: psycopg.Connection, turn: dict, speech: dict, state: dict) -> None:
        failed = bool(speech["metadata"].get("speech_failed"))
        kind = "speech.failed" if failed else "speech.accepted"
        payload: dict[str, Any] = {"turn_id": turn["id"], "stage": turn["stage"]}
        code, told = None, speech["metadata"].get("obligations") or []
        if failed:  # an offered seat's decline or deadline left its code on the row
            found = conn.execute(
                "SELECT error_code FROM agents_debate.turns WHERE id = %s", (turn["id"],)
            ).fetchone()
            code = payload["code"] = (
                (found and found[0]) or speech["metadata"].get("error_code") or "AGENT_FAILED"
            )
        else:
            text, meta = speech["content"], speech["metadata"]  # the prose; the footer is in meta
            sha = meta.get("content_sha256") or hashlib.sha256(text.encode()).hexdigest()
            payload |= {"text": text, "content_sha256": sha}  # the sha covers the text as sent
            payload |= {k: meta[k] for k in ("ledger_parse", "footer_code", "footer", "evidence")
                        if k in meta}  # fmt: skip
            dropped_items = meta.get("ledger_dropped_items") or []
            payload["ledger"] = {
                "dropped": meta.get("ledger_dropped", 0), "obligations": told,
                "misses": meta.get("ledger_misses") or [],
                **({"dropped_items": dropped_items} if dropped_items else {}),
            }  # fmt: skip
        c = self.claim
        seq = store.append(conn, c, kind, payload, round_=turn["round"], seat_id=turn["seat_id"])
        if failed and speech["metadata"].get("circuit_opened"):
            # The breaker muted the seat: the room's People panel and its forecast read it from
            # this event (ADENG-3), and the seat's row says so until it speaks again.
            seat = state.get("agents", {}).get(turn["seat"]) or {}
            store.append(
                conn, c, "seat.muted",
                {"code": code, "reopen_round": seat.get("circuit_reopen_round")},
                round_=turn["round"], seat_id=turn["seat_id"],
            )  # fmt: skip
            conn.execute(
                "UPDATE agents_debate.seats SET status = 'muted', muted_until_round = %s"
                " WHERE id = %s",
                (seat.get("circuit_reopen_round"), turn["seat_id"]),
            )
        elif not failed:  # a muted seat that speaks again closed its breaker
            conn.execute(
                "UPDATE agents_debate.seats SET status = 'active', muted_until_round = NULL"
                " WHERE id = %s AND status = 'muted'",
                (turn["seat_id"],),
            )
        updated = conn.execute(
            "UPDATE agents_debate.turns SET status = %s, text = %s, sources = %s::jsonb,"
            " speech_seq = %s, error_code = %s, obligations = %s::jsonb WHERE id = %s"
            " AND status IN ('offered', 'claimed', 'submitted')",
            ("failed" if failed else "accepted", None if failed else speech["content"],
             json.dumps(speech.get("resources") or [], default=str), seq, code,
             json.dumps(told), turn["id"]),
        ).rowcount  # fmt: skip
        if updated != 1:  # someone else accepted or expired this turn: we no longer hold it
            raise LeaseLost
        conn.execute(
            "UPDATE agents_debate.debates SET engine_state = %s::jsonb, reclaims = 0,"
            " current_turn_id = NULL WHERE id = %s",
            (snapshot(state), c.debate_id),
        )

    def _finish(self, conn: psycopg.Connection, state: dict) -> None:
        """The end: the result once, ``result.ready``, ``debate.completed``, the lease let go."""
        c = self.claim
        code = state["termination_status"].get("code") or "max_rounds"
        status = "stopped" if code == "stopped" else "completed"
        reason = END_REASON.get(code, code)
        rounds = state["current_round"]
        dropped = conn.execute(
            "UPDATE agents_debate.interventions SET status = 'dropped' WHERE debate_id = %s"
            " AND status = 'queued' RETURNING id::text, event_seq",
            (c.debate_id,),
        ).fetchall()
        for intervention_id, _seq in sorted(dropped, key=lambda r: r[1]):
            store.append(conn, c, "intervention.dropped",
                         {"intervention_id": intervention_id, "reason": "ended"})  # fmt: skip
        booked.write(conn, c, (state.get("ledger") or [])[self.logged :], self.letters)  # the close
        # The document is computed from the stored ledger, seats and speeches (row 7.5).
        document, text = compose(
            conn, c.debate_id, status, reason, synthesis_of(state), rounds, judge_model_of(state)
        )
        conn.execute(
            "INSERT INTO agents_debate.results (debate_id, tenant, document, markdown)"
            " VALUES (%s, agents_debate.ad_tenant(), %s::jsonb, %s) ON CONFLICT DO NOTHING",
            (c.debate_id, document.model_dump_json(), text),
        )
        store.append(conn, c, "result.ready", {"status": status}, round_=rounds)
        self._end(conn, status, reason, state)

    def _end(self, conn: psycopg.Connection, status: str, reason: str, state: Any = None) -> None:
        """``debate.completed``, then the ended status (the gate takes no event after it), then
        the lease let go. Without ``state`` the stored round and snapshot stay."""
        c = self.claim
        row = conn.execute(
            "SELECT coalesce(%s, round), floor(extract(epoch FROM now() - started_at))::int"
            " FROM agents_debate.debates WHERE id = %s",
            (state and state["current_round"], c.debate_id),
        ).fetchone()
        assert row is not None
        store.append(conn, c, "debate.completed", {"status": status, "reason": reason,
                     "rounds": row[0], "duration_s": row[1]}, round_=row[0])  # fmt: skip
        conn.execute(
            "UPDATE agents_debate.debates SET status = %s, status_reason = %s, ended_at = now(),"
            " round = %s, engine_state = coalesce(%s::jsonb, engine_state) WHERE id = %s",
            (status, reason, row[0], state and snapshot(state), c.debate_id),
        )
        store.release(conn, c)


def _stage(state: dict) -> str:
    return str(DebateStage(state["current_stage"]).value)
