"""``agents-debate run`` end to end, and how the runner waits on an offered turn (row 5.5).

``run`` creates and starts a debate, follows it, and takes its creator's human seat from the
terminal (CRIT-CON-03: no seat reads the server's terminal any more); the test plays the
connected seat over HTTP with its seat token while a real runner runs the debate, and ``run``
exits 0 with the result on stdout, published to memory with its credential. The wait rules of
``runner/seats.py`` are read against real turn rows: a submitted turn gives its text, a
declined one its code, a connected turn nobody claimed for 60 s is ``AGENT_OFFLINE`` (never once a claim landed), a turn past its deadline
``AGENT_TIMEOUT``, and a human seat's turn fails at once once nobody holds the seat (ADENG-25). ``agents-debate seat --once`` takes a connected seat's turn with the local CLI
and its speech is accepted (W5-06), on Claude Code and, under the canary's verdict, on Codex (wave
M row M.4). Gate tier 2 only.
"""

import json
import os
import signal
import subprocess
import sys
import threading

import httpx

from agents_debate.runner.seats import _look
from tests.integration.test_connected_seats import agent_with_token, answer, auth, take
from tests.runner.support import events, fake_cli, one, start_runner, status, wait_until
from tests.service.support import join, person, serving
from tests.store.support import connect, make_team, new_user
from tests.test_codex_canary import DEBATER_LINE, fake_codex, shape_of, starts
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
    # run publishes at the end with the caller's credential (ruling D3; row 8.3)
    assert result["memory"]["published"]["by"] == a.user_id
    assert "Published to memory" in finished.stderr
    with connect("owner") as conn:
        said = conn.execute(
            "SELECT t.text FROM agents_debate.turns t JOIN agents_debate.seats s ON s.id = t.seat_id"
            " WHERE t.debate_id = %s AND s.name = 'Me' AND t.status = 'accepted' ORDER BY t.round",
            (str(result["debate_id"]),),
        ).fetchall()
    assert [row[0] for row in said] == ["First words.", "Second words.", "Last words."]


def _turn(
    conn, status: str, deadline: str, claimed: bool = False, kind: str = "connected",
    holder: str | None = None, **extra,
) -> str:  # fmt: skip
    owner = new_user()
    tenant = make_team(owner, *([holder] if holder else []))  # a holder is a member (ADFIX-3-1)
    debate = conn.execute(
        "INSERT INTO agents_debate.debates (tenant, topic, created_by, status) VALUES"
        " (%s, 'Waits', %s, 'running') RETURNING id",
        (tenant, owner),
    ).fetchone()[0]
    seat = conn.execute(
        "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, kind,"
        " user_id) VALUES (%s, %s, 0, 'S', 'support', %s, %s) RETURNING id",
        (tenant, debate, kind, holder),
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


def test_a_human_seat_nobody_holds_fails_its_turn_and_other_turns_wait():
    """R2 lenses:ADENG-25: read against real rows. A human seat's turn fails at once once its
    holder left the seat and nobody claimed the turn; a seat still held, a connected seat's
    turn (no holder to lose) and a claimed turn are left to wait. The holder who is no longer
    a member is read in a runner's transaction (test_departed_holders.py): that lookup answers
    only within the lease's context."""
    from agents_debate.runner.seats import NOBODY, _left_turn, _unheld

    with connect("owner") as conn:
        unheld = _turn(conn, "offered", "5 minutes", kind="human")
        pending = _turn(conn, "pending", "5 minutes", kind="human")
        held = _turn(conn, "offered", "5 minutes", kind="human", holder=new_user())
        claimed = _turn(conn, "claimed", "5 minutes", True, kind="human")
        connected = _turn(conn, "offered", "5 minutes")
        assert _unheld(conn, unheld, "human") == NOBODY
        assert _unheld(conn, pending, "human") == NOBODY
        assert _unheld(conn, held, "human") is None
        assert _unheld(conn, claimed, "human") is None
        assert _unheld(conn, connected, "connected") is None
        assert _left_turn(conn, unheld, False) is True and _left_turn(conn, pending, False) is True
        assert _left_turn(conn, unheld, False) is False  # its code is on the row already
        asked = [unheld, pending, held, claimed, connected]
        rows = conn.execute(
            "SELECT status, error_code FROM agents_debate.turns WHERE id = ANY(%s::uuid[])"
            " ORDER BY array_position(%s::uuid[], id)",  # as asked, not as the scan meets them
            (asked, asked),  # fmt: skip
        ).fetchall()
    # Each left turn is ``offered`` with its code: the row the accept transaction of the speech
    # takes, and none ``turns.next`` can claim (R2 fixes:ADFIX-2-1).
    assert rows == [
        ("offered", "AGENT_OFFLINE"),
        ("offered", "AGENT_OFFLINE"),
        ("offered", None),
        ("claimed", None),
        ("offered", None),
    ]  # fmt: skip


def test_a_human_seat_released_mid_run_fails_its_next_turn_without_the_wait(room, tmp_path):
    """R2 lenses:ADENG-25: the host leaves a human seat during a running debate; its offered
    turn fails ``AGENT_OFFLINE`` within seconds, not after its 900 s deadline."""
    api, a, _b, team = room
    body = {"topic": "Who speaks after the host leaves a seat?", "start": True,
            "seats": [{"name": "Lin", "stance": "support", "kind": "human"},
                      {"name": "Bo", "stance": "oppose", "kind": "claude_code"}],
            "config": {"rounds": 3, "web_search": False}}  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()
    debate, seat = made["id"], next(s["id"] for s in made["seats"] if s["name"] == "Lin")
    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log")
    try:
        wait_until(lambda: events(debate, "turn.offered") == 1, 60, "the human seat's turn")
        left = api.put(f"/ad/v1/w/{team}/debates/{debate}/seats/{seat}/assignee",
                       json={"release": True}, headers=auth(a.token))  # fmt: skip
        assert left.status_code == 200
        wait_until(
            lambda: one(
                "SELECT count(*) FROM agents_debate.events WHERE debate_id = %s"
                " AND type = 'speech.failed' AND payload->>'code' = 'AGENT_OFFLINE'", debate,
            )[0] == 1, 30, "the turn of the seat nobody holds to fail",  # fmt: skip
        )
    finally:
        api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(a.token))
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    turn = one(
        "SELECT t.status, t.error_code, now() < t.deadline_at FROM agents_debate.turns t"
        " JOIN agents_debate.seats s ON s.id = t.seat_id WHERE t.debate_id = %s AND s.name = 'Lin'"
        " ORDER BY t.round, t.attempt LIMIT 1",  # the turn that was offered: the seat's first
        debate,
    )  # fmt: skip
    assert turn == ("failed", "AGENT_OFFLINE", True)  # long before its deadline


def test_a_member_removed_from_the_workspace_loses_their_human_seat_and_its_turn_fails(
    room, tmp_path
):
    """R3 lenses:ADSEC-7, ADENG-5: the host gives a human seat to a member and the owner removes
    the member from the workspace. The seat goes free as a released one does, and its offered
    turn fails ``AGENT_OFFLINE`` within seconds, not after its 900 s deadline."""
    api, a, _b, team = room
    gone = person()  # this test's own member: the room's stays for the tests after it
    join(a, team, gone)
    body = {"topic": "Who speaks after a member is removed?", "start": True,
            "seats": [{"name": "Lin", "stance": "support", "kind": "human"},
                      {"name": "Bo", "stance": "oppose", "kind": "claude_code"}],
            "config": {"rounds": 3, "web_search": False}}  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()
    debate, seat = made["id"], next(s["id"] for s in made["seats"] if s["name"] == "Lin")
    given = api.put(f"/ad/v1/w/{team}/debates/{debate}/seats/{seat}/assignee",
                    json={"user_id": gone.user_id}, headers=auth(a.token))  # fmt: skip
    assert given.status_code == 200
    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log")
    try:
        wait_until(lambda: events(debate, "turn.offered") == 1, 60, "the human seat's turn")
        removed = api.delete(f"/ad/v1/w/{team}/members/{gone.user_id}", headers=auth(a.token))
        assert removed.status_code == 204
        wait_until(
            lambda: one(
                "SELECT count(*) FROM agents_debate.events WHERE debate_id = %s"
                " AND type = 'speech.failed' AND payload->>'code' = 'AGENT_OFFLINE'", debate,
            )[0] == 1, 30, "the turn of the seat nobody holds to fail",  # fmt: skip
        )
    finally:
        api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(a.token))
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    assert one("SELECT user_id FROM agents_debate.seats WHERE id = %s", seat) == (None,)
    freed = one(
        "SELECT payload->>'user_id', actor_id FROM agents_debate.events"
        " WHERE debate_id = %s AND type = 'seat.assigned' ORDER BY seq DESC LIMIT 1",
        debate,
    )  # fmt: skip
    assert freed == (None, a.user_id)  # the owner freed it, as seats assign --release would
    assert one(
        "SELECT count(*) FROM agents_debate.audit_log WHERE tenant = %s AND action = 'seat.assigned'"
        " AND target = %s AND actor_user_id = %s AND detail->>'user_id' IS NULL",
        team, str(seat), a.user_id,
    ) == (1,)  # fmt: skip
    turn = one(
        "SELECT t.status, t.error_code, now() < t.deadline_at FROM agents_debate.turns t"
        " JOIN agents_debate.seats s ON s.id = t.seat_id WHERE t.debate_id = %s AND s.name = 'Lin'"
        " ORDER BY t.round, t.attempt LIMIT 1",  # the turn that was offered: the seat's first
        debate,
    )  # fmt: skip
    assert turn == ("failed", "AGENT_OFFLINE", True)  # long before its deadline


def test_a_seat_left_between_its_turns_fails_the_next_one_and_the_debate_runs_on(room, tmp_path):
    """R2 fixes:ADFIX-2-1: the host leaves a human seat while another seat has the turn. The
    seat's next turn opens ``pending``; its at-once failure is stored as any offered turn's is
    (``speech.failed`` with ``AGENT_OFFLINE``), and the debate goes on to its end. The failure
    used to be coded on the ``pending`` row, which the accept transaction cannot store: it
    raised ``LeaseLost``, the runner dropped the debate, and three reclaims later it ended
    ``failed``/``reclaim_limit`` with no result."""
    api, a, _b, team = room
    body = {"topic": "Who speaks after the host leaves a seat between turns?", "start": True,
            "seats": [{"name": "Lin", "stance": "support", "kind": "human"},
                      {"name": "Bo", "stance": "oppose", "kind": "claude_code"}],
            "config": {"rounds": 3, "web_search": False}}  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()
    by_name = {s["name"]: s["id"] for s in made["seats"]}
    debate, seat, other = made["id"], by_name["Lin"], by_name["Bo"]
    runner = start_runner(fake_cli(tmp_path, seconds=3), tmp_path / "runner.log")

    def count(kind: str, seat_id: str | None = None, code: str | None = None) -> int:
        """Stored events of ``kind``, for the seat alone when given, with ``payload.code``."""
        sql = "SELECT count(*) FROM agents_debate.events WHERE debate_id = %s AND type = %s"
        params: list = [debate, kind]
        if seat_id:
            sql += " AND seat_id = %s"
            params.append(seat_id)
        if code:
            sql += " AND payload->>'code' = %s"
            params.append(code)
        return one(sql, *params)[0]

    try:
        wait_until(lambda: count("turn.offered") == 1, 60, "the human seat's first turn")
        mine = take(api, team, a.token, debate_id=debate, seat_id=seat)
        assert mine.status_code == 200, mine.text
        said = answer(api, team, a.token, mine.json(), "First words.")
        assert said.status_code == 200, said.text
        wait_until(lambda: count("turn.claimed", other) == 1, 60, "the other seat's turn")
        left = api.put(f"/ad/v1/w/{team}/debates/{debate}/seats/{seat}/assignee",
                       json={"release": True}, headers=auth(a.token))  # fmt: skip
        assert left.status_code == 200
        wait_until(
            lambda: count("speech.failed", seat, "AGENT_OFFLINE") >= 1,
            60,
            "the next turn of the seat nobody holds to fail",
        )
        wait_until(lambda: status(debate)[0] == "completed", 180, "the debate's end")
    finally:
        api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(a.token))
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    turns = one(
        "SELECT array_agg(t.status || '/' || coalesce(t.error_code, '-') ORDER BY t.round, t.attempt)"
        " FROM agents_debate.turns t JOIN agents_debate.seats s ON s.id = t.seat_id"
        " WHERE t.debate_id = %s AND s.name = 'Lin'", debate,
    )[0]  # fmt: skip
    assert turns[0] == "accepted/-" and "failed/AGENT_OFFLINE" in turns[1:]
    assert set(turns[1:]) <= {"failed/AGENT_OFFLINE"}  # none left open, none ended another way
    assert status(debate)[0] == "completed"  # a result: not failed/reclaim_limit
    assert one("SELECT reclaims FROM agents_debate.debates WHERE id = %s", debate) == (0,)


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


def test_a_claim_that_lands_while_the_runner_looks_is_not_marked_offline():
    with connect("owner") as conn:
        waiting = _turn(conn, "offered", "5 minutes")

    class Racing:  # the seat's turns.next commits between the look's read and its update
        def __init__(self, conn):
            self.conn = conn

        def execute(self, sql, params):
            if sql.startswith("UPDATE"):
                with connect("owner") as other:
                    other.execute("UPDATE agents_debate.turns SET status = 'claimed',"
                                  " claimed_at = now() WHERE id = %s", (waiting,))  # fmt: skip
            return self.conn.execute(sql, params)

    with connect("owner") as conn:
        assert _look(Racing(conn), waiting, "connected", 61) is None
    turn = one("SELECT status, error_code FROM agents_debate.turns WHERE id = %s", waiting)
    assert turn == ("claimed", None)


def test_seat_once_takes_a_connected_turn_with_the_local_cli(room, tmp_path):
    api, a, _b, team = room
    token = agent_with_token(api, a, team, "once-box")
    secret = tmp_path / "seat-token"
    secret.write_text(token + "\n")
    secret.chmod(0o600)
    body = {"topic": "Should a seat pull its own turn?", "start": True,
            "seats": [{"name": "Ada", "stance": "support", "kind": "connected", "agent": "once-box"},
                      {"name": "Bo", "stance": "oppose", "kind": "claude_code"}],
            "config": {"rounds": 3, "web_search": False}}  # fmt: skip
    debate = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()["id"]
    bin_dir = fake_cli(tmp_path, seconds=0.1)
    runner = start_runner(bin_dir, tmp_path / "runner.log")
    try:
        with serving() as url:
            env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTS_")}
            env |= {"AGENTS_DEBATE_URL": url, "PATH": f"{bin_dir}{os.pathsep}{env['PATH']}"}
            seated = subprocess.run(
                [sys.executable, "-m", "agents_debate", "--lang", "en", "--workspace", team,
                 "seat", "--agent", "once-box", "--once", "--seat-token-file", str(secret)],
                capture_output=True, text=True, timeout=180, env=env,
            )  # fmt: skip
        assert seated.returncode == 0, seated.stderr[-2000:]
        wait_until(lambda: events(debate, "speech.accepted") >= 1, 30, "the seat's speech")
        said = one(
            "SELECT t.text FROM agents_debate.turns t JOIN agents_debate.seats s"
            " ON s.id = t.seat_id WHERE t.debate_id = %s AND s.name = 'Ada'"
            " AND t.status = 'accepted'", debate,
        )  # fmt: skip
        assert said is not None and "A fake view" in said[0]
    finally:
        api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(a.token))
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)


def test_seat_once_takes_a_connected_turn_on_codex_under_the_canary_s_verdict(
    room, tmp_path, monkeypatch
):
    """Wave M row M.4 (I-093): ``--provider codex`` with the switch in the seat's own environment
    and a Codex read canary that prints REFUSED, on real services. The canary tests' fake ``codex``
    answers the seat's canary and then its turn, started as the runner's Codex debater is; the
    speech is accepted. The runner asks both canaries (it offers both kinds here) and runs the
    debate's ``claude_code`` seat and the judge on the fake ``claude``; the seat asks Codex's alone.
    A runner's row stays seen for 60 s after it stops, so the codex rows are aged at the end: no
    later test of the run meets a codex runner that is gone (as ``test_codex_offer_live.py``)."""
    api, a, _b, team = room
    token = agent_with_token(api, a, team, "codex-box")
    secret = tmp_path / "seat-token"
    secret.write_text(token + "\n")
    secret.chmod(0o600)
    body = {"topic": "Should a seat pull its own turn on Codex?", "start": True,
            "seats": [{"name": "Ada", "stance": "support", "kind": "connected", "agent": "codex-box"},
                      {"name": "Bo", "stance": "oppose", "kind": "claude_code"}],
            "config": {"rounds": 3, "web_search": False}}  # fmt: skip
    debate = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()["id"]
    bin_dir = fake_cli(tmp_path / "claude", seconds=0.1)
    record = fake_codex(tmp_path, monkeypatch, "is_refused")
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    runner = start_runner(bin_dir, tmp_path / "runner.log", kinds="claude_code,codex")
    try:
        with serving() as url:
            env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTS_")}
            env |= {"AGENTS_DEBATE_URL": url, "PATH": f"{tmp_path}{os.pathsep}{env['PATH']}",
                    "AD_ENABLE_CODEX": "1"}  # fmt: skip
            seated = subprocess.run(
                [sys.executable, "-m", "agents_debate", "--lang", "en", "--workspace", team,
                 "seat", "--agent", "codex-box", "--provider", "codex", "--once",
                 "--seat-token-file", str(secret)],
                capture_output=True, text=True, timeout=180, env=env,
            )  # fmt: skip
        assert seated.returncode == 0, seated.stderr[-2000:]
        wait_until(lambda: events(debate, "speech.accepted") >= 1, 30, "the seat's speech")
        said = one(
            "SELECT t.text FROM agents_debate.turns t JOIN agents_debate.seats s"
            " ON s.id = t.seat_id WHERE t.debate_id = %s AND s.name = 'Ada'"
            " AND t.status = 'accepted'", debate,
        )  # fmt: skip
        turns = [start for start in starts(record) if "SYSTEM INSTRUCTIONS" in start["prompt"]]
    finally:
        api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(a.token))
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
        with connect("owner") as conn:  # committed on exit: the throwaway owner, not a role
            conn.execute(
                "UPDATE agents_debate.runners SET last_seen_at = now() - interval '1 day'"
                " WHERE 'codex' = ANY(kinds)"
            )
    assert said is not None and said[0] == "A fake speech."
    # The canary once in each process, the runner's and the seat's, then the seat's one turn.
    assert len(turns) == 1
    (turn,) = turns
    assert shape_of(turn["argv"]) == [  # a Codex debater's line, search off as the debate asks
        "--config", 'web_search="disabled"', *DEBATER_LINE[1:],
    ]  # fmt: skip
    # The turn's system prompt and instruction, as the engine hands them to a debater.
    assert turn["prompt"].startswith("SYSTEM INSTRUCTIONS:\n")
    assert "Should a seat pull its own turn on Codex?" in turn["prompt"]
