"""The runner on a real Postgres with a fake debater CLI (rescue row 5.2; design 10 section 5).

The Wave 5 check: ``kill -9`` the runner after the second speech; a second runner finishes the
debate from the stored snapshot; ``seq`` has no gap and no seat has two accepted speeches for
one round. Also: a stop kills the turn's CLI child and ends the debate ``stopped`` (NEW-022);
a store that stays away pauses the debate with ``store_unavailable`` and keeps the speech
(B17); the fourth reclaim in a row ends a debate ``failed`` (B11); a runner whose epoch was
taken writes nothing. Gate tier 2 only.
"""

import os
import signal
import threading
import time

import pytest

from agents_debate.runner import drive, store
from tests.runner.support import (
    events,
    fake_cli,
    first_in_queue,
    one,
    queue_debate,
    start_runner,
    status,
    wait_until,
)
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def test_a_second_runner_finishes_the_debate_of_a_killed_one(tmp_path):
    bin_dir = fake_cli(tmp_path, seconds=1.0)
    debate = queue_debate(rounds=3)
    first = start_runner(bin_dir, tmp_path / "runner.log")
    try:
        wait_until(lambda: events(debate, "speech.accepted") >= 2, 120, "two speeches")
    finally:
        first.send_signal(signal.SIGKILL)
        first.wait(timeout=10)
    with connect("owner") as conn:  # 45 s pass in one statement
        conn.execute(
            "UPDATE agents_debate.debates SET lease_until = now() - interval '1 second'"
            " WHERE id = %s",
            (debate,),
        )
    second = start_runner(bin_dir, tmp_path / "runner.log")
    try:
        wait_until(lambda: status(debate)[0] == "completed", 180, "the debate to complete")
    finally:
        second.terminate()
        second.wait(timeout=60)

    assert status(debate) == ("completed", "max_rounds")
    seqs = [r[0] for r in rows("SELECT seq FROM agents_debate.events WHERE debate_id = %s"
                               " ORDER BY seq", debate)]  # fmt: skip
    assert seqs == list(range(1, len(seqs) + 1))
    assert events(debate, "debate.resumed") == 1
    per_round = rows(
        "SELECT seat_id, round, count(*) FROM agents_debate.events WHERE debate_id = %s"
        " AND type = 'speech.accepted' GROUP BY seat_id, round", debate,
    )  # fmt: skip
    assert len(per_round) == 6 and all(count == 1 for *_, count in per_round)
    accepted = one(
        "SELECT count(*) FROM agents_debate.turns WHERE debate_id = %s AND status = 'accepted'",
        debate,
    )[0]
    assert accepted == 6
    assert one("SELECT count(*) FROM agents_debate.results WHERE debate_id = %s", debate)[0] == 1


def test_a_stop_kills_the_turns_cli_child_and_ends_the_debate_stopped(tmp_path):
    bin_dir = fake_cli(tmp_path, seconds=120)
    debate = first_in_queue(queue_debate())
    runner = start_runner(bin_dir, tmp_path / "runner.log")
    pids = tmp_path / "pids"
    try:
        wait_until(lambda: pids.exists() and pids.read_text().strip(), 60, "a speech to start")
        child = int(pids.read_text().split()[0])
        with connect("owner") as conn:
            conn.execute(
                "UPDATE agents_debate.debates SET stop_requested_at = now() WHERE id = %s",
                (debate,),
            )
        stopped_at = time.monotonic()
        wait_until(lambda: status(debate)[0] == "stopped", 30, "the stop")
        assert time.monotonic() - stopped_at < 10
    finally:
        runner.terminate()
        runner.wait(timeout=60)

    assert status(debate) == ("stopped", "stopped_by_host")
    wait_until(lambda: not alive(child), 10, "the CLI child to die")
    assert events(debate, "speech.accepted") == 0
    turn = one("SELECT status FROM agents_debate.turns WHERE debate_id = %s", debate)
    assert turn == ("canceled",)
    document = one("SELECT document FROM agents_debate.results WHERE debate_id = %s", debate)[0]
    assert document["synthesis"]["reason"] == "STOPPED"


def test_a_store_that_stays_away_pauses_the_debate_and_keeps_the_speech(tmp_path, monkeypatch):
    """The schedule itself, with the production constants against the lease, is tier 1
    (``test_store_outage.py``); here the real store is kept away past the commit tries."""
    bin_dir = fake_cli(tmp_path, seconds=3)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(drive, "STORE_TRIES", 2)
    monkeypatch.setattr(drive, "STORE_GAP", 0.2)
    debate = first_in_queue(queue_debate())
    claim = store.claim("test-runner-pause", ["claude_code"])
    assert claim is not None and claim.debate_id == debate
    driver = drive.Driver(claim, threading.Event())
    thread = threading.Thread(target=driver.run)
    thread.start()
    try:
        wait_until(lambda: one("SELECT count(*) FROM agents_debate.turns WHERE debate_id = %s"
                               " AND status = 'claimed'", debate)[0] == 1, 60, "a turn")  # fmt: skip
        with connect("owner") as conn, conn.transaction():  # ad_runner's lock_timeout is 2 s
            conn.execute("SELECT 1 FROM agents_debate.debates WHERE id = %s FOR UPDATE", (debate,))
            time.sleep(9)  # past the two tries: the runner is now in its pause loop
        thread.join(timeout=60)
        assert not thread.is_alive()
    finally:
        driver.abandon()
        thread.join(timeout=30)

    assert status(debate) == ("paused", "store_unavailable")
    held = one("SELECT runner_id, engine_state IS NOT NULL FROM agents_debate.debates"
               " WHERE id = %s", debate)  # fmt: skip
    assert held == (None, True)
    assert events(debate, "speech.accepted") == 1
    paused = one("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                 " AND type = 'control.paused'", debate)[0]  # fmt: skip
    assert paused == {"by": "system", "reason": "store_unavailable"}


@pytest.fixture
def expired():
    """A running debate whose runner died; its lease ran out. Ended afterwards."""
    debate = first_in_queue(queue_debate())
    yield lambda reclaims: one(
        "UPDATE agents_debate.debates SET status = 'running', runner_id = 'dead-runner',"
        " lease_until = now() - interval '1 second', reclaims = %s, engine_state = '{}'"
        " WHERE id = %s RETURNING id::text", reclaims, debate,
    )[0]  # fmt: skip
    one("UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL WHERE id = %s"
        " AND status = 'running' RETURNING id", debate)  # fmt: skip


def test_the_fourth_reclaim_in_a_row_ends_the_debate_failed(expired):
    debate = expired(3)

    assert store.claim("test-runner-cap", ["claude_code"]) is None
    assert status(debate) == ("failed", "reclaim_limit")
    done = one("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
               " AND type = 'debate.completed'", debate)[0]  # fmt: skip
    assert done["status"] == "failed" and done["reason"] == "reclaim_limit"


def test_a_reclaim_raises_the_epoch_and_the_old_epoch_writes_nothing(expired):
    debate = expired(2)

    claim = store.claim("test-runner-fence", ["claude_code"])
    assert claim is not None and claim.debate_id == debate and claim.resumed
    resumed = one("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                  " AND type = 'debate.resumed'", debate)[0]  # fmt: skip
    assert resumed["reclaims"] == 3 and resumed["epoch"] == claim.epoch
    with store.held(claim) as conn:
        store.append(conn, claim, "round.started", {"stage": "opening"}, round_=1)
    one("UPDATE agents_debate.debates SET lease_epoch = lease_epoch + 1 WHERE id = %s"
        " RETURNING id", debate)  # another runner took it  # fmt: skip
    with pytest.raises(store.LeaseLost), store.held(claim):
        pass
    assert events(debate, "round.started") == 1


def rows(sql: str, *params) -> list:
    with connect("owner") as conn:
        return conn.execute(sql, params).fetchall()


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True
