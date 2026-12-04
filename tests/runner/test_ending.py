"""What the end of a held debate writes, in order (``runner/ending.py``).

The store itself is tier 2 (``tests/runner/test_runner_live.py``); here a connection that
answers as the store would shows the order, which the gate depends on: the result and
``result.ready`` come before ``debate.completed``, the event the gate takes last, and the lease
is let go after it.
"""

from types import SimpleNamespace

from agents_debate.core.state import create_initial_state
from agents_debate.runner import ending, store


class FakeConn:
    """Records every statement with its parameters; ``fetchone`` answers from ``fetched``."""

    def __init__(self, *fetched):
        self.statements: list[tuple[str, object]] = []
        self.fetched = list(fetched)

    def execute(self, sql, params=None):
        self.statements.append((" ".join(sql.split()), params))
        return SimpleNamespace(
            rowcount=1, fetchall=lambda: [], fetchone=lambda: self.fetched.pop(0)
        )


def judged_state() -> dict:
    """A debate after its judge spoke on ``m``: round 2, one ledger entry, nothing stored yet."""
    state = create_initial_state("Topic?", [{"name": "Bo"}, {"name": "Cy"}], {})
    state["current_round"] = 2
    state["ledger"] = [{"type": "claim.added", "label": "A1"}]
    state["messages"].append(
        {"agent_name": "Judge", "metadata": {"judge_model": "m", "synthesis": {"decided": False}}}
    )
    return state


def record_ends(monkeypatch) -> list[tuple[str, dict, dict]]:
    written: list[tuple[str, dict, dict]] = []
    monkeypatch.setattr(
        store,
        "append",
        lambda _conn, _claim, kind, payload, **where: written.append((kind, payload, where)) or 7,
    )
    monkeypatch.setattr(
        store, "release", lambda _conn, _claim, *_args: written.append(("release", {}, {})) or 1
    )
    return written


def test_the_result_is_written_once_then_the_debate_completes_and_the_lease_is_let_go(monkeypatch):
    written = record_ends(monkeypatch)
    closed: list[list] = []
    monkeypatch.setattr(
        ending.booked, "write", lambda _conn, _claim, entries, _seats: closed.append(entries)
    )
    asked: dict = {}

    def compose(_conn, debate_id, status, reason, synthesis, rounds, judge_model=None):
        asked.update(
            debate_id=debate_id,
            status=status,
            reason=reason,
            rounds=rounds,
            judge_model=judge_model,
        )
        return SimpleNamespace(model_dump_json=lambda: '{"schema": "debate-result/1"}'), "# Verdict"

    monkeypatch.setattr(ending, "compose", compose)
    conn = FakeConn((2, 90))  # the stored round and the seconds the debate ran
    state = judged_state()

    ending.finish(conn, store.Claim("d1", "r1", 1, False), state, logged=0, letters={"A": "s-bo"})

    assert [(kind, where.get("round_")) for kind, _payload, where in written] == [
        ("result.ready", 2),
        ("debate.completed", 2),
        ("release", None),
    ]
    assert written[0][1] == {"status": "completed"}
    assert written[1][1] == {
        "status": "completed",
        "reason": "max_rounds",
        "rounds": 2,
        "duration_s": 90,
    }
    # The document is composed from the state as its judge left it: on the judge's own model.
    assert (asked["debate_id"], asked["status"], asked["rounds"], asked["judge_model"]) == (
        "d1",
        "completed",
        2,
        "m",
    )
    assert closed == [state["ledger"]]  # the ledger's close is stored before the result
    beginnings = [
        "UPDATE agents_debate.interventions SET status = 'dropped'",
        "INSERT INTO agents_debate.results",
        "SELECT coalesce(%s, round)",
        "UPDATE agents_debate.debates SET status = %s, status_reason",  # the release is recorded above
    ]
    sqls = [sql for sql, _params in conn.statements]
    assert len(sqls) == len(beginnings)
    for sql, first_words in zip(sqls, beginnings):
        assert sql.startswith(first_words), sql
    assert conn.statements[1][1] == ("d1", '{"schema": "debate-result/1"}', "# Verdict")
    assert conn.statements[3][1][:2] == ("completed", "max_rounds")  # the ended status


def test_a_debate_the_store_refused_ends_on_its_stored_round_and_snapshot(monkeypatch):
    written = record_ends(monkeypatch)
    conn = FakeConn((3, 40))

    ending.end(conn, store.Claim("d1", "r1", 1, False), "failed", "store_rejected")

    assert [(kind, payload) for kind, payload, _where in written] == [
        (
            "debate.completed",
            {"status": "failed", "reason": "store_rejected", "rounds": 3, "duration_s": 40},
        ),
        ("release", {}),
    ]
    sql, params = conn.statements[1]
    assert sql.startswith("UPDATE agents_debate.debates SET status = %s")
    assert params == ("failed", "store_rejected", 3, None, "d1")  # no snapshot of its own
