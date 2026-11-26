"""A seat whose breaker opened is muted, and the room learns it (R1 lenses:ADENG-3, ADWEB-3).

The engine opens a seat's circuit after three failures in a row (or a failed recovery probe)
and the moderator passes the seat over from then on. ``seat.muted`` is in the event catalogue
and the web reads it for the People panel and the speaking forecast, but nothing wrote it.
"""

import threading
from types import SimpleNamespace

from agents_debate.core.state import create_initial_state
from agents_debate.engine.accept import failed_speech_command
from agents_debate.runner import drive, store


class FakeConn:
    """Records every statement the runner's transaction makes, answering as one row would."""

    def __init__(self):
        self.statements: list[tuple[str, object]] = []

    def execute(self, sql, params=None):
        self.statements.append((" ".join(sql.split()), params))
        return SimpleNamespace(rowcount=1, fetchone=lambda: None)


def three_failures() -> dict:
    """The state after Bo's third failure in a row: its breaker is open, and it reopens at round 3."""
    state = create_initial_state("Topic?", [{"name": "Bo"}, {"name": "Cy"}], {})
    state["current_round"] = 2
    for _ in range(3):
        state = {**state, **failed_speech_command(SimpleNamespace(name="Bo"), state, []).update}
    return state


def test_the_failure_that_opened_the_breaker_says_so_on_its_line():
    state = create_initial_state("Topic?", [{"name": "Bo"}, {"name": "Cy"}], {})
    marks = []
    for _ in range(3):
        state = {**state, **failed_speech_command(SimpleNamespace(name="Bo"), state, []).update}
        own = [m for m in state["messages"] if (m.get("metadata") or {}).get("speech_failed")]
        marks.append(
            own[-1]["metadata"].get("circuit_opened")
        )  # Bo's line, not the notice after it

    assert marks == [False, False, True]  # the third consecutive failure mutes the seat


def test_the_failure_that_muted_the_seat_stores_the_mute_and_marks_the_seat(monkeypatch):
    recorded: list[tuple[str, dict, dict]] = []
    monkeypatch.setattr(
        store,
        "append",
        lambda _conn, _claim, kind, payload, **where: recorded.append((kind, payload, where))
        or len(recorded),
    )
    conn = FakeConn()
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())

    state = three_failures()
    failure = [m for m in state["messages"] if (m.get("metadata") or {}).get("speech_failed")][-1]

    driver._accept(
        conn,
        {"id": "t3", "seat": "Bo", "seat_id": "s-bo", "round": 2, "stage": "rebuttal"},
        failure,
        state,
    )

    assert [(kind, where["seat_id"], where["round_"]) for kind, _payload, where in recorded] == [
        ("speech.failed", "s-bo", 2),
        ("seat.muted", "s-bo", 2),  # right after the failure that muted it
    ]
    assert recorded[1][1] == {"code": "AGENT_FAILED", "reopen_round": 3}
    assert (
        "UPDATE agents_debate.seats SET status = 'muted', muted_until_round = %s WHERE id = %s",
        (3, "s-bo"),
    ) in conn.statements


def test_a_muted_seat_that_speaks_again_is_active_again(monkeypatch):
    recorded: list[str] = []
    monkeypatch.setattr(
        store, "append", lambda _conn, _claim, kind, _payload, **_where: recorded.append(kind) or 1
    )
    conn = FakeConn()
    driver = drive.Driver(store.Claim("d1", "r1", 1, False), threading.Event())
    speech = {"content": "Back in the debate.", "metadata": {}, "resources": []}

    driver._accept(
        conn,
        {"id": "t9", "seat": "Bo", "seat_id": "s-bo", "round": 3, "stage": "closing"},
        speech,
        {},
    )

    assert recorded == ["speech.accepted"]
    assert (
        "UPDATE agents_debate.seats SET status = 'active', muted_until_round = NULL"
        " WHERE id = %s AND status = 'muted'",
        ("s-bo",),
    ) in conn.statements
