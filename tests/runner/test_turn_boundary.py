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
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from agents_debate.core.state import create_initial_state
from agents_debate.engine import termination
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
