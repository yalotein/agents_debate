"""The turn boundary reads a debate's status under its row lock (R1 lenses:ADENG-5).

A pause lands at the next turn boundary: there the runner reads ``paused`` and lets the debate
go. A resume is a compare-and-set under the same row lock (``service/control.py``) that hands a
paused debate back to the runner whose lease still stands. Read without the lock, a resume
could commit between the runner's read and its release, and the debate was left ``running`` with
no runner and no lease. The same locked read carries the row's deadline, which a resume during a
turn moves and which the engine is handed again at each boundary (R2 lenses:ADENG-26). The store
itself is tier 2 (``tests/runner/test_runner_live.py``); here a connection that says whether it
holds the lock shows the read takes it before anything else.
"""

import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from agents_debate.core.state import create_initial_state, create_message
from agents_debate.engine import termination
from agents_debate.engine.moderator import ModeratorNode
from agents_debate.engine.termination import limit_command
from agents_debate.runner import drive, store


class LockedConn:
    """Records each statement; ``locked`` turns true on the first one that locks the row."""

    def __init__(self, status: tuple):
        self.statements: list[tuple[str, bool]] = []
        self.locked = False
        self.status = status

    def execute(self, sql, params=None):
        sql = " ".join(sql.split())
        if sql.endswith("FOR UPDATE"):
            self.locked = True
        self.statements.append((sql, self.locked))
        return SimpleNamespace(rowcount=1, fetchone=lambda: self.status, fetchall=lambda: [])


def test_the_paused_debate_is_let_go_only_after_its_status_was_read_under_the_row_lock(monkeypatch):
    let_go: list[bool] = []
    monkeypatch.setattr(store, "release", lambda conn, _claim, *_args: let_go.append(conn.locked))
    conn = LockedConn(("paused", 2, None))
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())

    opened = driver._open(
        conn, {"seat": "Bo", "seat_id": "s-bo", "round": 2, "stage": "rebuttal"}, None
    )

    assert opened == {"paused": True}
    assert len(conn.statements) == 1  # the read, then the release
    assert conn.statements[0][0].startswith(
        "SELECT status, round, deadline_at FROM agents_debate.debates"
    )
    assert conn.statements[0][1] is True  # the read is the lock
    assert let_go == [True]  # so no resume lands between the two


def test_a_debate_that_is_not_paused_opens_its_turn(monkeypatch):
    conn = LockedConn(("running", 2, None))
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())

    driver._open(conn, {"seat": "Bo", "seat_id": "s-bo", "round": 2, "stage": "rebuttal"}, None)

    assert conn.locked is True and len(conn.statements) > 1  # on to the turn's row


def test_a_resume_during_a_turn_moves_the_deadline_the_engine_holds(monkeypatch):
    """R2 lenses:ADENG-26: the runner read the row's deadline once, in load(), and the engine's
    copy was never read again while the same runner held the debate. A resume before the turn's
    boundary moved the row's deadline by the pause's length (control.resume), so the engine
    ended the debate time_limit that much early. The boundary reads the row's deadline under
    the lock and hands it to the engine."""
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())
    old = datetime.now(timezone.utc) + timedelta(minutes=10)  # read once, in load()
    moved = old + timedelta(minutes=2)  # a two-minute pause during a turn, then a resume

    class Clock(datetime):  # the moderator's clock: a minute after the deadline the engine held
        @classmethod
        def now(cls, tz=None):
            return old + timedelta(minutes=1)

    monkeypatch.setattr(termination, "datetime", Clock)
    driver.deadline = (old, "time_limit")
    state = create_initial_state("Topic?", [{"name": "Bo"}], {})
    state["config"]["termination"] = {
        "max_rounds": 5, "deadline_at": old.isoformat(), "deadline_reason": "time_limit",
    }  # fmt: skip
    assert limit_command(state) is not None  # at the copy the engine was left with: time_limit
    conn = LockedConn(("running", 2, moved))

    opened = driver._open(
        conn, {"seat": "Bo", "seat_id": "s-bo", "round": 2, "stage": "rebuttal"}, None
    )
    driver._current_deadline(state, opened["deadline_at"])  # what _steps does after _open

    assert opened["deadline_at"] == moved
    assert conn.statements[0][1] is True  # read in the statement that takes the lock
    assert limit_command(state) is None  # the row's deadline is the engine's now
    assert driver.deadline == (moved, "time_limit")

    limited = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())
    limited.deadline = (datetime.now(timezone.utc), "pause_limit")  # ends at the judge at once
    state["config"]["termination"]["deadline_reason"] = "pause_limit"
    before = dict(state["config"]["termination"])
    limited._current_deadline(state, moved)
    assert state["config"]["termination"] == before  # a pause limit keeps its own deadline


def test_the_moderator_tests_the_time_limit_on_the_row_s_deadline_after_a_resume_in_a_turn(
    monkeypatch,
):
    """R2 fixes:ADFIX-2-4: the engine's copy of the deadline was handed the row's only after the
    moderator's chunk. The moderator's first act is the time limit, and its chunk comes once it
    has run: a resume during a turn (the runner still held the debate, so load() did not run
    again) moved the row's deadline, and the moderator, run past the old one, ended the debate
    time_limit that much early. The accept transaction reads the row's deadline after the speech,
    and _steps hands it to the engine before the moderator runs again. The engine's order, with
    its real moderator node: the node decides, the seat's speech is stored, the node runs again."""
    old = datetime.now(timezone.utc) + timedelta(minutes=10)  # read once, in load()
    moved = old + timedelta(minutes=2)  # a two-minute pause during the turn, then a resume

    class Clock(datetime):
        at = old - timedelta(minutes=1)  # the first turn opens before the deadline load() read

        @classmethod
        def now(cls, tz=None):
            return cls.at

    monkeypatch.setattr(termination, "datetime", Clock)
    row = SimpleNamespace(deadline=old)  # the debate's row, as the store answers it

    class Conn:
        """Answers _open's statements, the accept transaction's and nothing else."""

        def execute(self, sql, params=None):
            sql = " ".join(sql.split())
            if sql.startswith("SELECT status, round, deadline_at"):
                read: tuple | None = ("running", 1, row.deadline)
            elif sql.startswith("INSERT INTO agents_debate.turns"):
                read = ("t1", 1)
            elif sql.startswith("SELECT deadline_at FROM agents_debate.debates"):
                read = (row.deadline,)
            elif sql.startswith("SELECT speech_seq IS NOT NULL"):
                read = (False,)
            else:
                read = None
            return SimpleNamespace(rowcount=1, fetchone=lambda: read, fetchall=lambda: [])

    @contextmanager
    def held(_claim):
        yield Conn()

    monkeypatch.setattr(store, "held", held)
    monkeypatch.setattr(store, "append", lambda *_args, **_kw: 1)
    monkeypatch.setattr(drive.accepted.booked, "write", lambda *_args, **_kw: None)
    monkeypatch.setattr(drive.ending, "finish", lambda *_args, **_kw: None)
    decisions: list = []

    def stream(state, config, stream_mode):
        """The engine's order: a node runs when the loop asks for what follows its predecessor."""
        first = ModeratorNode()(state)  # the time limit first, then the first speaker
        yield ("updates", {"moderator": first})
        opened = {**state, **first.update}
        yield ("values", opened)
        row.deadline, Clock.at = moved, old + timedelta(
            minutes=1
        )  # paused during the turn, resumed
        speech = create_message(first.goto.removeprefix("agent_"), "A speech.", opened)
        spoken = {**opened, "messages": [*opened["messages"], speech]}
        yield ("updates", {first.goto: None})
        yield ("values", spoken)
        decisions.append(ModeratorNode()(spoken))  # past the deadline load() read
        yield ("updates", {"moderator": decisions[-1]})
        yield ("values", {**spoken, **decisions[-1].update})

    engine = SimpleNamespace(
        agents={"Bo": None, "Cy": None},
        thread_id="d1",
        config=SimpleNamespace(
            topic="Topic?",
            model_dump=lambda: {},
            agents=[
                SimpleNamespace(model_dump=lambda name=name: {"name": name})
                for name in ("Bo", "Cy")
            ],
            termination=SimpleNamespace(model_dump=lambda: {"max_rounds": 5}),
        ),
        graph=SimpleNamespace(stream=stream),
    )
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())
    driver.deadline = (old, "time_limit")  # what load() left, before the pause moved the row's
    seats = {name: {"id": f"s-{name.lower()}", "kind": "claude_code"} for name in ("Bo", "Cy")}

    driver._steps(engine, seats, None)

    (decided,) = decisions
    assert decided.goto == "agent_Cy"  # the row's deadline is the engine's: on to the next speaker
    assert driver.deadline == (moved, "time_limit")
