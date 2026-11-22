"""``agents-debate run`` end to end, and how the runner waits on an offered turn (row 5.5).

``run`` creates and starts a debate, follows it, and takes its creator's human seat from the
terminal (CRIT-CON-03: no seat reads the server's terminal any more); the test plays the
connected seat over HTTP with its seat token while a real runner runs the debate, and ``run``
exits 0 with the result on stdout. The wait rules of ``runner/seats.py`` are read against real
turn rows: a submitted turn gives its text, a declined one its code, a connected turn nobody
claimed for 60 s is ``AGENT_OFFLINE``, and a turn past its deadline ``AGENT_TIMEOUT``. Gate
tier 2 only.
"""

import json
import os
import signal
import subprocess
import sys
import threading

import httpx

from agents_debate.runner.seats import _look
from tests.integration.test_connected_seats import agent_with_token, auth
from tests.runner.support import events, fake_cli, one, start_runner, status, wait_until
from tests.service.support import serving
from tests.store.support import connect, make_team, new_user
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def test_run_follows_a_debate_and_takes_the_creators_human_seat_from_the_terminal(room, tmp_path):
    api, a, _b, team = room
    token = agent_with_token(api, a, team, "run-box")
    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log")
    done = threading.Event()
    try:
        with serving() as url:

            def play() -> None:  # the connected seat, played by the test (E16)
                while not done.is_set():
                    got = httpx.post(f"{url}/ad/v1/w/{team}/turns/next", json={"wait_s": 2},
                                     headers=auth(token), timeout=30)  # fmt: skip
                    if got.status_code == 200:
                        turn = got.json()
                        httpx.post(f"{url}/ad/v1/w/{team}/turns/{turn['turn_id']}/speech",
                                   json={"turn_token": turn["turn_token"], "text": "Seat says."},
                                   headers=auth(token), timeout=30)  # fmt: skip

            player = threading.Thread(target=play, daemon=True)
            player.start()
            env = {**os.environ, "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_API_KEY": a.token}
            finished = subprocess.run(
                [sys.executable, "-m", "agents_debate", "--json", "--workspace", team, "run",
                 "Should the CLI take a person's turn?", "--seat", "Ada:support:connected:run-box",
                 "--seat", "Me:oppose:human", "--rounds", "3", "--no-web-search", "--timeout", "180"],
                input="First words.\n\nSecond words.\n\nLast words.\n\n",
                capture_output=True, text=True, timeout=240, env=env,
            )  # fmt: skip
            done.set()
            player.join(10)
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    assert finished.returncode == 0, finished.stderr[-2000:]
    result = json.loads(finished.stdout)
    assert result["status"] == "completed" and result["status_reason"] == "max_rounds"
    assert "Your turn as Me" in finished.stderr and "speech.accepted" in finished.stderr
    with connect("owner") as conn:
        said = conn.execute(
            "SELECT t.text FROM agents_debate.turns t JOIN agents_debate.seats s ON s.id = t.seat_id"
            " WHERE t.debate_id = %s AND s.name = 'Me' AND t.status = 'accepted' ORDER BY t.round",
            (str(result["debate_id"]),),
        ).fetchall()
    assert [row[0] for row in said] == ["First words.", "Second words.", "Last words."]


def _turn(conn, status: str, deadline: str, claimed: bool = False, **extra) -> str:
    owner = new_user()
    tenant = make_team(owner)
    debate = conn.execute(
        "INSERT INTO agents_debate.debates (tenant, topic, created_by, status) VALUES"
        " (%s, 'Waits', %s, 'running') RETURNING id",
        (tenant, owner),
    ).fetchone()[0]
    seat = conn.execute(
        "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, kind)"
        " VALUES (%s, %s, 0, 'S', 'support', 'connected') RETURNING id",
        (tenant, debate),
    ).fetchone()[0]
    return conn.execute(
        "INSERT INTO agents_debate.turns (tenant, debate_id, seat_id, round, stage, status,"
        " deadline_at, claimed_at, text, error_code) VALUES (%s, %s, %s, 1, 'opening', %s,"
        f" now() + interval '{deadline}', %s, %s, %s) RETURNING id::text",
        (
            tenant,
            debate,
            seat,
            status,
            "now" if claimed else None,
            extra.get("text"),
            extra.get("code"),
        ),
    ).fetchone()[0]


def test_the_runner_reads_an_answer_a_decline_a_no_show_and_a_late_turn():
    with connect("owner") as conn:
        answered = _look(conn, _turn(conn, "submitted", "5 minutes", True, text="Hi."), "human", 0)
        assert answered.success and answered.result == "Hi."
        declined = _turn(conn, "submitted", "5 minutes", True, code="AGENT_DECLINED")
        assert _look(conn, declined, "connected", 0).error == "AGENT_DECLINED"
        waiting = _turn(conn, "offered", "5 minutes")
        assert _look(conn, waiting, "connected", 30) is None  # still within the 60 s
        assert _look(conn, waiting, "human", 61) is None  # a person gets the whole deadline
        assert _look(conn, waiting, "connected", 61).error == "AGENT_OFFLINE"
        late = _turn(conn, "claimed", "-1 second", True)
        assert _look(conn, late, "human", 0).error == "AGENT_TIMEOUT"
        codes = conn.execute(
            "SELECT error_code FROM agents_debate.turns WHERE id = ANY(%s::uuid[]) ORDER BY 1",
            ([waiting, late],),
        ).fetchall()
    assert [c[0] for c in codes] == ["AGENT_OFFLINE", "AGENT_TIMEOUT"]  # turns.submit is closed


def test_a_stop_cancels_an_offered_turn_so_nobody_can_take_it_later(room, tmp_path):
    api, a, _b, team = room
    token = agent_with_token(api, a, team, "stop-box")
    body = {"topic": "Stop now?", "start": True, "config": {"rounds": 3, "web_search": False},
            "seats": [{"name": n, "stance": s, "kind": "connected", "agent": "stop-box"}
                      for n, s in (("A", "support"), ("B", "oppose"))]}  # fmt: skip
    debate = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()["id"]
    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log")
    try:
        wait_until(lambda: events(debate, "turn.offered") == 1, 60, "the first offer")
        stop = api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(a.token))
        assert stop.status_code == 200
        wait_until(lambda: status(debate)[0] == "stopped", 60, "the stop")
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    offered = one("SELECT status FROM agents_debate.turns WHERE debate_id = %s", debate)
    assert offered == ("canceled",)  # not left open beside an ended debate
    assert api.post(f"/ad/v1/w/{team}/turns/next", headers=auth(token)).status_code == 204
