"""The one accept transaction (``runner/accepted.py``): what a speech's commit holds.

The store itself is tier 2 (``tests/runner/test_runner_live.py``); here a connection that answers
as the store would shows what the transaction writes, and in which order, for a speech, for a
speech a stop killed, for a retry after a commit whose answer was lost, and for a turn another
runner took first.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from agents_debate.core.state import create_initial_state
from agents_debate.runner import accepted, store

TURN = {"id": "t1", "seat": "Bo", "seat_id": "s-bo", "round": 1, "stage": "opening"}
CLAIM = store.Claim("d1", "r1", 1, False)


class Conn:
    """Records every statement; answers the reads of the transaction as told."""

    def __init__(self, landed=False, code=None, closed_first=False, deadline=None):
        self.statements: list[tuple[str, object]] = []
        self.landed, self.code, self.closed_first = landed, code, closed_first
        self.deadline = deadline  # the debate row's ``deadline_at`` as the store holds it

    def execute(self, sql, params=None):
        sql = " ".join(sql.split())
        self.statements.append((sql, params))
        if sql.startswith("SELECT deadline_at"):
            row = (self.deadline,)
        else:
            row = (self.landed,) if "speech_seq IS NOT NULL" in sql else (self.code,)
        updated = (
            0
            if self.closed_first and sql.startswith("UPDATE agents_debate.turns SET status")
            else 1
        )
        return SimpleNamespace(fetchone=lambda: row, rowcount=updated)


def speech_of(text="A speech.", **metadata):
    return {
        "agent_name": "Bo",
        "content": text,
        "metadata": {"intervention_id": "m1", **metadata},
        "resources": [{"url": "https://a.example/one"}],
    }


@pytest.fixture
def written(monkeypatch):
    """The events the transaction appends and the ledger rows it writes, in order."""
    log: list[tuple[str, object]] = []
    monkeypatch.setattr(
        store,
        "append",
        lambda _conn, _claim, kind, payload, **_where: log.append((kind, payload)) or 7,
    )
    monkeypatch.setattr(
        accepted.booked,
        "write",
        lambda _conn, _claim, entries, _letters: log.append(("ledger", entries)),
    )
    monkeypatch.setattr(store, "pause", lambda _conn, _claim, reason: log.append(("pause", reason)))
    return log


def test_a_speech_is_delivered_then_stored_then_snapshotted(written):
    conn = Conn()
    state = create_initial_state("Topic?", [{"name": "Bo"}, {"name": "Cy"}], {})
    state["ledger"] = [{"type": "claim.added", "label": "A1"}]

    accepted.speech(conn, CLAIM, TURN, [speech_of()], state, None, 0, {"A": "s-bo"})

    assert [
        (kind, payload if kind != "speech.accepted" else payload["text"])
        for kind, payload in written
    ] == [
        ("intervention.delivered", {"intervention_id": "m1", "turn_id": "t1"}),
        ("speech.accepted", "A speech."),
        ("ledger", state["ledger"]),
    ]
    sqls = [sql for sql, _params in conn.statements]
    beginnings = [
        "SELECT speech_seq IS NOT NULL FROM agents_debate.turns",
        "UPDATE agents_debate.interventions SET status = 'delivered'",
        "UPDATE agents_debate.seats SET status = 'active'",
        "UPDATE agents_debate.turns SET status = %s, text = %s, sources = %s::jsonb",
        "UPDATE agents_debate.debates SET engine_state = %s::jsonb, reclaims = 0",
        "SELECT deadline_at FROM agents_debate.debates WHERE id = %s",  # last: what _steps hands the engine (ADFIX-2-4)
    ]  # fmt: skip
    assert len(sqls) == len(beginnings)
    for sql, first in zip(sqls, beginnings):
        assert sql.startswith(first), sql
    assert conn.statements[3][1][:2] == ("accepted", "A speech.")


def test_a_speech_a_stop_killed_cancels_the_turn_and_says_nothing(written):
    conn = Conn()

    accepted.speech(conn, CLAIM, TURN, [], {}, None, 0, {})

    assert written == []  # no event, no ledger row
    assert [sql for sql, _params in conn.statements][1].startswith(
        "UPDATE agents_debate.turns SET status = 'canceled'"
    )


def test_a_retry_after_a_lost_answer_writes_nothing_twice(written):
    conn = Conn(landed=True)

    accepted.speech(conn, CLAIM, TURN, [speech_of()], {}, None, 0, {})

    assert written == []
    assert [sql for sql, _params in conn.statements] == [
        "SELECT speech_seq IS NOT NULL FROM agents_debate.turns WHERE id = %s",
        "SELECT deadline_at FROM agents_debate.debates WHERE id = %s",  # a read, after a retry too
    ]


def test_the_transaction_answers_the_row_s_deadline_as_it_read_it_after_the_speech(written):
    """R2 fixes:ADFIX-2-4: the runner hands the engine the row's deadline before the moderator,
    whose first act tests the time limit, runs again; a resume during the turn moved it."""
    moved = datetime.now(timezone.utc) + timedelta(minutes=12)

    stored = accepted.speech(Conn(deadline=moved), CLAIM, TURN, [speech_of()], {}, None, 0, {})
    cancelled = accepted.speech(Conn(deadline=moved), CLAIM, TURN, [], {}, None, 0, {})
    retried = accepted.speech(
        Conn(landed=True, deadline=moved), CLAIM, TURN, [speech_of()], {}, None, 0, {}
    )

    assert (stored, cancelled, retried) == (moved, moved, moved)  # after a speech, a stop, a retry


def test_the_pause_the_same_write_asked_for_lands_after_the_speech(written):
    conn = Conn()
    state = create_initial_state("Topic?", [{"name": "Bo"}, {"name": "Cy"}], {})

    accepted.speech(conn, CLAIM, TURN, [speech_of()], state, "store_unavailable", 0, {})

    assert written[-1] == ("pause", "store_unavailable")
    assert [kind for kind, _payload in written] == [
        "intervention.delivered",
        "speech.accepted",
        "ledger",
        "pause",
    ]


def test_a_failure_keeps_the_code_the_turn_row_already_holds(written):
    conn = Conn(code="AGENT_TIMEOUT")

    accepted.accept(
        conn, CLAIM, TURN, speech_of("", speech_failed=True, error_code="AGENT_FAILED"), {}
    )

    (failed,) = [payload for kind, payload in written if kind == "speech.failed"]
    assert failed["code"] == "AGENT_TIMEOUT"  # the row's code wins over the speech's own


def test_a_turn_another_runner_took_first_ends_this_one_s_hold(written):
    conn = Conn(closed_first=True)

    with pytest.raises(store.LeaseLost):
        accepted.speech(conn, CLAIM, TURN, [speech_of()], {}, None, 0, {})

    assert not [
        sql for sql, _params in conn.statements if sql.startswith("UPDATE agents_debate.debates")
    ]
