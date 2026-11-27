"""The runner's writes against the store's rules, on a real Postgres (rescue Wave 5 review).

A debate the API ended takes no more writes from its runner, even inside a transaction already
past the gate (W5-02). A turn boundary and a speech written again after a commit whose answer
was lost store one turn and one speech, and a long Chinese debate's snapshot passes 1 MiB
(W5-04, W5-01). A write the store refuses for good ends the debate ``failed`` at once instead of
leaving it to three reclaims (W5-01). The lease is renewed while the engine probes its CLI
(W5-07). Gate tier 2 only.
"""

import json
import os
import threading
import time
import uuid

import pytest

from agents_debate.providers.process import READY_KINDS
from agents_debate.runner import accepted, drive, store
from tests.runner.support import events, fake_cli, first_in_queue, one, queue_debate, status
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


@pytest.fixture
def claim_one():
    """Queue a debate and claim it; whatever is still open afterwards is ended."""
    made = []

    def make() -> tuple[str, store.Claim]:
        debate = first_in_queue(queue_debate())
        claim = store.claim(f"test-runner-{uuid.uuid4().hex[:8]}", ["claude_code"])
        assert claim is not None and claim.debate_id == debate
        made.append(debate)
        return debate, claim

    yield make
    for debate in made:
        one("UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL WHERE id = %s"
            " AND status IN ('queued', 'running', 'paused') RETURNING id", debate)  # fmt: skip


def test_a_debate_the_api_ended_takes_no_more_writes_from_its_runner(claim_one):
    debate, claim = claim_one()
    with store.held(claim) as conn:  # a transaction already past the gate
        one("UPDATE agents_debate.debates SET status = 'stopped' WHERE id = %s RETURNING id",
            debate)  # what the API's end() does  # fmt: skip
        with pytest.raises(store.LeaseLost):
            store.append(conn, claim, "round.started", {"stage": "opening"}, round_=1)
    with pytest.raises(store.LeaseLost), store.held(claim):
        pass
    assert events(debate, "round.started") == 0


def test_a_turn_and_a_speech_written_twice_are_stored_once(claim_one):
    debate, claim = claim_one()
    driver = drive.Driver(claim, threading.Event())
    seat = one("SELECT id::text FROM agents_debate.seats WHERE debate_id = %s AND name = 'Ada'",
               debate)[0]  # fmt: skip
    turn = {"seat": "Ada", "round": 1, "seat_id": seat, "offered": False, "stage": "opening"}
    for _ in range(2):  # the second time is the retry after a commit whose answer was lost
        with store.held(claim) as conn:
            turn["id"] = driver._open(conn, turn, None)["id"]
    assert events(debate, "round.started") == 1 and events(debate, "turn.claimed") == 1
    assert one("SELECT count(*) FROM agents_debate.turns WHERE debate_id = %s", debate) == (1,)

    speech = {"agent_name": "Ada", "content": "论" * 2000, "metadata": {}}
    state = {"messages": [speech] * 180}  # 9 seats x 20 rounds of 6 KB speeches: over 1 MiB
    for _ in range(2):
        with store.held(claim) as conn:
            accepted.speech(  # the driver's accept transaction (runner/accepted.py)
                conn, claim, turn, [speech], state, None, driver.logged, driver.letters
            )
    assert events(debate, "speech.accepted") == 1
    stored = one("SELECT octet_length(engine_state::text) FROM agents_debate.debates"
                 " WHERE id = %s", debate)[0]  # fmt: skip
    assert stored > 1048576


def test_a_write_the_store_refuses_for_good_ends_the_debate_failed(
    claim_one, tmp_path, monkeypatch
):
    bin_dir = fake_cli(tmp_path, seconds=0.1)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(accepted, "snapshot", lambda _state: json.dumps({"pad": "x" * 16777216}))
    debate, claim = claim_one()
    driver = drive.Driver(claim, threading.Event())
    thread = threading.Thread(target=driver.run)
    thread.start()
    thread.join(timeout=120)
    assert not thread.is_alive()

    assert status(debate) == ("failed", "store_rejected")
    assert one("SELECT runner_id FROM agents_debate.debates WHERE id = %s", debate) == (None,)
    done = one("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
               " AND type = 'debate.completed'", debate)[0]  # fmt: skip
    assert done["status"] == "failed" and done["reason"] == "store_rejected"
    assert events(debate, "speech.accepted") == 0  # its transaction was refused as a whole


def test_the_lease_is_renewed_while_the_engine_probes_its_cli(claim_one, tmp_path, monkeypatch):
    bin_dir = fake_cli(tmp_path, seconds=60, probe=9)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(store, "LEASE_SECONDS", 5)
    monkeypatch.setattr(drive, "HEARTBEAT_SECONDS", 1)
    READY_KINDS.discard("claude")  # a fresh runner: the engine's set-up probes the CLI
    debate, claim = claim_one()
    driver = drive.Driver(claim, threading.Event())
    thread = threading.Thread(target=driver.run)
    thread.start()
    try:
        time.sleep(7)  # past the 5 s lease, inside the 9 s probe
        held = one("SELECT lease_until > now(), lease_epoch FROM agents_debate.debates"
                   " WHERE id = %s", debate)  # fmt: skip
        assert held == (True, claim.epoch)
    finally:
        driver.abandon()
        thread.join(timeout=60)
