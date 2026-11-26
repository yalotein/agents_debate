"""The turn boundary reads a debate's status under its row lock (R1 lenses:ADENG-5).

A pause lands at the next turn boundary: there the runner reads ``paused`` and lets the debate
go. A resume is a compare-and-set under the same row lock (``service/control.py``) that hands a
paused debate back to the runner whose lease still stands. Read without the lock, a resume
could commit between the runner's read and its release, and the debate was left ``running`` with
no runner and no lease. The store itself is tier 2 (``tests/runner/test_runner_live.py``); here
a connection that says whether it holds the lock shows the read takes it before anything else.
"""

import threading
from types import SimpleNamespace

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
    conn = LockedConn(("paused", 2))
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())

    opened = driver._open(
        conn, {"seat": "Bo", "seat_id": "s-bo", "round": 2, "stage": "rebuttal"}, None
    )

    assert opened == {"paused": True}
    assert len(conn.statements) == 1  # the read, then the release
    assert conn.statements[0][0].startswith("SELECT status, round FROM agents_debate.debates")
    assert conn.statements[0][1] is True  # the read is the lock
    assert let_go == [True]  # so no resume lands between the two


def test_a_debate_that_is_not_paused_opens_its_turn(monkeypatch):
    conn = LockedConn(("running", 2))
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())

    driver._open(conn, {"seat": "Bo", "seat_id": "s-bo", "round": 2, "stage": "rebuttal"}, None)

    assert conn.locked is True and len(conn.statements) > 1  # on to the turn's row
