"""Host controls, interventions and run limits on real services (rescue row 5.4; design 10
section 6; plan Wave 5 check: ten interventions from two users are all delivered, in order).

The API runs in process; debates run on a real runner process with the fake debater CLI of
``tests/runner/support.py``. Pause, resume and stop are compare-and-set: of two pauses at once
one wins and the other gets ``DEBATE_STATE_CONFLICT``. A stop of a paused debate ends it at
once and cancels its open turn, even while a runner still holds it (W5-03). Gate tier 2 only.
"""

import signal
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from tests.runner.support import events, fake_cli, one, start_runner, status, wait_until
from tests.service.support import join, new_team, person
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


@pytest.fixture(scope="module")
def room():
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with TestClient(create_app()) as api:
        yield api, a, b, team


def auth(who) -> dict:
    return {"Authorization": f"Bearer {who.token}"}


def code_of(response) -> str:
    return response.json()["error"]["code"]


def make(room, seats: int = 2, rounds: int = 3, start: bool = True, **limits) -> str:
    api, a, _b, team = room
    body = {
        "topic": "Should rooms be live?",
        "seats": [{"name": n, "stance": s, "kind": "claude_code"}
                  for n, s in zip(("Ana", "Ben", "Cy"), ("support", "oppose", "neutral"))][:seats],
        "config": {"rounds": rounds, "web_search": False, "limits": limits},
        "start": start,
    }  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a))
    assert made.status_code == 201, made.text
    return made.json()["id"]


def act(room, who, debate: str, verb: str, **body):
    api, *_, team = room
    return api.post(f"/ad/v1/w/{team}/debates/{debate}/{verb}", json=body, headers=auth(who))


def say(room, who, debate: str, text: str, **fields):
    return act(room, who, debate, "interventions", text=text, **fields)


def types(debate: str) -> list[str]:
    with connect("owner") as conn:
        found = conn.execute(
            "SELECT type FROM agents_debate.events WHERE debate_id = %s ORDER BY seq", (debate,)
        ).fetchall()
    return [row[0] for row in found]


def test_only_the_host_steers_and_two_pauses_at_once_give_one_winner(room):
    api, a, b, team = room
    debate = make(room, start=False)
    draft = act(room, a, debate, "pause")  # a draft is not running
    assert (draft.status_code, code_of(draft)) == (409, "DEBATE_STATE_CONFLICT")
    started = act(room, a, debate, "start")
    assert started.status_code == 200 and started.json()["status"] == "queued"
    assert one("SELECT local_kinds FROM agents_debate.debates WHERE id = %s", debate) == (
        ["claude_code"],)  # fmt: skip
    assert code_of(act(room, b, debate, "pause")) == "HOST_REQUIRED"

    with ThreadPoolExecutor(2) as pool:
        both = list(pool.map(lambda _: act(room, a, debate, "pause", note="tea"), range(2)))
    assert sorted(r.status_code for r in both) == [200, 409]
    loser = next(r for r in both if r.status_code == 409)
    assert loser.json()["error"]["details"] == {"status": "paused"}
    assert types(debate).count("control.paused") == 1

    posted = say(room, b, debate, "Who pays?", kind="question", idempotency_key="q-1")
    assert posted.status_code == 202, posted.text
    again = say(room, b, debate, "Who pays?", kind="question", idempotency_key="q-1")
    assert again.json() == posted.json()
    resumed = act(room, a, debate, "resume")
    assert resumed.json()["status"] == "queued"  # no runner holds it

    assert act(room, a, debate, "stop", note="enough").json()["status"] == "stopped"
    assert status(debate) == ("stopped", "stopped_by_host")
    assert code_of(act(room, a, debate, "stop")) == "DEBATE_STATE_CONFLICT"
    assert code_of(say(room, b, debate, "late")) == "DEBATE_STATE_CONFLICT"
    assert types(debate)[-4:] == ["control.stop_requested", "intervention.dropped",
                                  "result.ready", "debate.completed"]  # fmt: skip
    assert_stopped_result(room, debate)  # a queued debate no runner holds (NEW-141)


def assert_stopped_result(room, debate: str) -> None:
    api, a, _b, team = room
    got = api.get(f"/ad/v1/w/{team}/debates/{debate}/result", headers=auth(a))
    assert got.status_code == 200, got.text
    body = got.json()
    assert (body["status"], body["status_reason"]) == ("stopped", "stopped_by_host")
    assert body["synthesis"]["method"] == "none" and body["synthesis"]["reason"] == "STOPPED"
    # Row 7.5: the whole document, every computed section present with no runner and no judge.
    assert body["schema"] == "debate-result/1" and body["unanswered_attacks"] == []
    assert "The debate was stopped. No synthesis was written." in body["markdown"]
    assert "## Claim map" in body["markdown"] and body["method"]["footers"] == {}


def test_a_stop_of_a_paused_debate_its_runner_still_holds_ends_it_now(room):
    _api, a, _b, _team = room
    debate = make(room, start=False)
    one("UPDATE agents_debate.debates SET status = 'paused', paused_at = now(),"
        " started_at = now(), runner_id = 'busy-runner', lease_until = now() + interval '1 minute'"
        " WHERE id = %s RETURNING id", debate)  # paused during a speech, still held  # fmt: skip
    seat = one("SELECT id, tenant FROM agents_debate.seats WHERE debate_id = %s LIMIT 1", debate)
    one("INSERT INTO agents_debate.turns (tenant, debate_id, seat_id, round, stage, status)"
        " VALUES (%s, %s, %s, 1, 'opening', 'claimed') RETURNING id",
        seat[1], debate, seat[0])  # fmt: skip

    stopped = act(room, a, debate, "stop")

    assert stopped.status_code == 200 and stopped.json()["status"] == "stopped"
    assert status(debate) == ("stopped", "stopped_by_host")  # not paused with a stop nobody acts on
    turns = one("SELECT array_agg(status) FROM agents_debate.turns WHERE debate_id = %s", debate)
    assert turns == (["canceled"],)
    assert_stopped_result(room, debate)  # paused: its runner will never finish it


def test_a_paused_debate_stopped_by_the_host_has_its_ledger_closed_in_its_result(room):
    """W7-08: no judge node runs for it, so the stop closes the ledger the same way, once."""
    api, a, _b, team = room
    debate = make(room, seats=3, start=False)
    one("UPDATE agents_debate.debates SET status = 'paused', paused_at = now(),"
        " started_at = now() WHERE id = %s RETURNING id", debate)  # fmt: skip
    with connect("owner") as conn:
        tenant, ana, ben, cy = conn.execute(
            "SELECT min(tenant), (array_agg(id ORDER BY position))[1],"
            " (array_agg(id ORDER BY position))[2], (array_agg(id ORDER BY position))[3]"
            " FROM agents_debate.seats WHERE debate_id = %s", (debate,)).fetchone()  # fmt: skip

        def claim(label, seat, status, seq):
            return conn.execute(
                "INSERT INTO agents_debate.claims (tenant, debate_id, label, seat_id, round, text,"
                " status, event_seq) VALUES (%s, %s, %s, %s, 1, %s, %s, %s) RETURNING id",
                (tenant, debate, label, seat, f"claim {label}", status, seq)).fetchone()[0]  # fmt: skip

        def rebut(claim_id, seat, seq, withdrawn=None):
            conn.execute(
                "INSERT INTO agents_debate.replies (tenant, debate_id, claim_id, seat_id, round,"
                " move, text, withdrawn_round, event_seq) VALUES (%s, %s, %s, %s, 2, 'rebut',"
                " 'no', %s, %s)", (tenant, debate, claim_id, seat, withdrawn, seq))  # fmt: skip

        rebut(claim("A1", ana, "contested", 1), ben, 4)  # Ana is told of it and ignores it
        claim("B1", ben, "open", 2)  # nobody ever replies
        rebut(claim("C1", cy, "open", 3), ben, 5, withdrawn=3)  # examined, then reopened (F52)
        conn.execute(
            "INSERT INTO agents_debate.turns (tenant, debate_id, seat_id, round, stage, status,"
            " obligations, speech_seq) VALUES (%s, %s, %s, 3, 'rebuttal', 'accepted',"
            " '[{\"label\": \"A1\", \"by\": \"B\"}]', 6)", (tenant, debate, ana))  # fmt: skip
        conn.execute(
            "INSERT INTO agents_debate.questions (tenant, debate_id, label, seat_id, to_seat_id,"
            " round, text) VALUES (%s, %s, 'Q1', %s, %s, 2, 'who pays?')",
            (tenant, debate, cy, ben))  # fmt: skip

    assert act(room, a, debate, "stop").json()["status"] == "stopped"

    body = api.get(f"/ad/v1/w/{team}/debates/{debate}/result", headers=auth(a)).json()
    assert [c["label"] for c in body["unanswered_attacks"]] == ["A1"]
    assert [c["label"] for c in body["unexamined"]] == ["B1", "C1"]
    assert [(s["source"], s["basis"]) for s in body["blind_spots"]] == [
        ("unanswered_attack", ["A1"]), ("unexamined_claim", ["B1"]),
        ("unanswered_question", ["Q1"])]  # fmt: skip
    assert [q["status"] for q in body["open_questions"]] == ["unanswered"]
    assert types(debate).count("blind_spot.added") == 3


def test_ten_interventions_from_two_people_reach_a_3x5_debate_in_order(room, tmp_path):
    _api, a, b, _team = room
    bin_dir = fake_cli(tmp_path, seconds=1.0)
    debate = make(room, seats=3, rounds=5)
    runner = start_runner(bin_dir, tmp_path / "runner.log")
    try:  # posted while the first speech is being produced: none is lost (DTR-05)
        wait_until(lambda: events(debate, "turn.claimed") >= 1, 60, "the first turn")
        with ThreadPoolExecutor(2) as pool:
            sent = list(pool.map(lambda n: say(room, (a, b)[n % 2], debate, f"note {n}"),
                                 range(10)))  # fmt: skip
        assert all(r.status_code == 202 for r in sent), [r.text for r in sent]
        wait_until(lambda: status(debate)[0] == "completed", 240, "the debate to complete")
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)

    assert status(debate) == ("completed", "max_rounds")
    assert events(debate, "speech.accepted") == 15
    assert events(debate, "intervention.delivered") == 10
    document = one("SELECT document FROM agents_debate.results WHERE debate_id = %s", debate)[0]
    assert document["synthesis"]["method"] == "judge_seat" and document["synthesis"]["text"]
    method = document["method"]  # no footer, no early stop (row 7.5: the whole method block)
    assert (method["early_stop"], method["misses"], method["footers"]) == (
        False,
        {},
        {"absent": 15},
    )
    posted = [
        str(r.json()["intervention_id"]) for r in sorted(sent, key=lambda r: r.json()["event_seq"])
    ]
    messages = one("SELECT engine_state FROM agents_debate.debates WHERE id = %s", debate)[0][
        "messages"]  # fmt: skip
    heard = [m["metadata"] for m in messages if m["metadata"].get("intervention_id")]
    assert [m["intervention_id"] for m in heard] == posted
    assert {m["sender"] for m in heard} == {a.email.split("@")[0], b.email.split("@")[0]}


def test_a_pause_lands_at_the_turn_boundary_and_a_resume_finishes_it(room, tmp_path):
    _api, a, _b, _team = room
    bin_dir = fake_cli(tmp_path, seconds=2.0)
    debate = make(room)
    runner = start_runner(bin_dir, tmp_path / "runner.log")
    try:
        wait_until(lambda: events(debate, "turn.claimed") >= 1, 60, "the first turn")
        assert act(room, a, debate, "pause").json()["status"] == "paused"
        wait_until(lambda: one("SELECT runner_id IS NULL FROM agents_debate.debates"
                               " WHERE id = %s", debate)[0], 60, "the runner to let go")  # fmt: skip
        # the speech in flight was kept, and no turn opened after it
        assert events(debate, "speech.accepted") == events(debate, "turn.claimed") >= 1
        (before,) = one("SELECT deadline_at FROM agents_debate.debates WHERE id = %s", debate)
        assert act(room, a, debate, "resume").json()["status"] == "queued"
        (after,) = one("SELECT deadline_at FROM agents_debate.debates WHERE id = %s", debate)
        assert after > before  # the pause does not count against the duration
        wait_until(lambda: status(debate)[0] == "completed", 120, "the debate to complete")
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    assert events(debate, "speech.accepted") == 6


def test_time_and_pause_limits_end_the_run_at_the_judge_with_their_reason(room, tmp_path):
    _api, a, _b, _team = room
    bin_dir = fake_cli(tmp_path, seconds=1.5)
    timed = make(room, rounds=20, max_duration_minutes=1)
    one("UPDATE agents_debate.debates SET deadline_at = now() + interval '20 seconds'"
        " WHERE id = %s RETURNING id", timed)  # a minute, made shorter  # fmt: skip
    idle = make(room)
    assert act(room, a, idle, "pause").status_code == 200
    one("UPDATE agents_debate.debates SET paused_at = now() - interval '2 days' WHERE id = %s"
        " RETURNING id", idle)  # past the default max_pause_minutes  # fmt: skip
    runner = start_runner(bin_dir, tmp_path / "runner.log")
    try:
        for debate in (timed, idle):
            wait_until(lambda: status(debate)[0] == "completed", 120, "the limit to end it")
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)

    assert status(timed) == ("completed", "time_limit")
    assert 0 < events(timed, "speech.accepted") < 40
    assert status(idle) == ("completed", "pause_limit")
    for debate in (timed, idle):
        assert events(debate, "result.ready") == 1
        done = one("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                   " AND type = 'debate.completed'", debate)[0]  # fmt: skip
        assert done["status"] == "completed"


def test_config_interventions_hosts_lets_participants_only_read(room):
    """Design 10 section 6 (NEW-144): "all" (the default) lets every member post; "hosts" only
    the host; any other value is refused on create and on update."""
    api, a, b, team = room
    default = make(room)
    assert say(room, b, default, "May I?").status_code == 202
    hosts = make(room, start=False)
    path = f"/ad/v1/w/{team}/debates/{hosts}"
    for value in ("everyone", 1):
        bad = api.patch(path, json={"config": {"interventions": value}}, headers=auth(a))
        assert code_of(bad) == "VALIDATION_ERROR", value
    set_ = api.patch(path, json={"config": {"interventions": "hosts"}}, headers=auth(a))
    assert set_.status_code == 200 and set_.json()["config"]["interventions"] == "hosts"
    assert act(room, a, hosts, "start").status_code == 200
    refused = say(room, b, hosts, "May I?")
    assert (refused.status_code, code_of(refused)) == (403, "HOST_REQUIRED")
    assert say(room, a, hosts, "I may.").status_code == 202
    body = {"topic": "T", "seats": [{"name": "A", "stance": "support", "kind": "claude_code"},
                                    {"name": "B", "stance": "oppose", "kind": "claude_code"}],
            "config": {"interventions": "nobody"}}  # fmt: skip
    created = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a))
    assert code_of(created) == "VALIDATION_ERROR"
