"""A human seat's holder who is no longer a member of the workspace (R3 fixes:ADFIX-3-1).

A membership ends by more roads than agents-debate's own ``members.remove``: the memory
service's team screen, ``am teams members remove`` and its route delete the membership row and
never reach the seat. The seat kept its holder, and the runner, which failed a turn at once only
for a seat nobody holds (ADENG-25), waited each of that seat's turns out to its deadline, though
the store's gate refuses a former member. The runner now asks, once per look, whether the holder
is still a member (migration 0008), and fails the turn at once, offered or claimed. Read against
real rows in a runner's transaction, and end to end with a runner.
Gate tier 2 only.
"""

import signal

from agents_debate.runner.seats import GONE, NOBODY, _left_turn, _unheld
from tests.integration.test_connected_seats import auth, take
from tests.runner.support import events, fake_cli, one, start_runner, wait_until
from tests.service.support import Person, join, person
from tests.store.support import connect, make_team, new_user
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

RUNNER, EPOCH = "r-departed", 3


def _held_debate(conn, tenant: str, owner: str) -> str:
    """A running debate that ``RUNNER`` holds at ``EPOCH``."""
    return conn.execute(
        "INSERT INTO agents_debate.debates (tenant, topic, created_by, status, runner_id,"
        " lease_epoch, lease_until) VALUES (%s, 'Holders', %s, 'running', %s, %s,"
        " now() + interval '1 minute') RETURNING id::text",
        (tenant, owner, RUNNER, EPOCH),
    ).fetchone()[0]


def _human_seat(conn, tenant: str, debate: str, position: int, holder: str | None) -> str:
    return conn.execute(
        "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, kind,"
        " user_id) VALUES (%s, %s, %s, %s, 'support', 'human', %s) RETURNING id::text",
        (tenant, debate, position, f"Seat {position}", holder),
    ).fetchone()[0]


def _turn(conn, tenant: str, debate: str, seat: str, status: str, claimant: str | None) -> str:
    """A turn of the seat; ``claimant`` is the holder who claimed it, if any."""
    return conn.execute(
        "INSERT INTO agents_debate.turns (tenant, debate_id, seat_id, round, stage, status,"
        " deadline_at, claimed_at, claimed_by) VALUES (%s, %s, %s, 1, 'opening', %s,"
        " now() + interval '5 minutes', %s, %s) RETURNING id::text",
        (tenant, debate, seat, status, "now" if claimant else None, f"user:{claimant}" if claimant else None),
    ).fetchone()[0]  # fmt: skip


def _end_membership(tenant: str, user: str) -> None:
    """What the memory service's own removal does: the membership row goes, and nothing else."""
    with connect("owner") as conn:
        conn.execute(
            "DELETE FROM agents_memory.memberships WHERE tenant = %s AND user_id = %s",
            (tenant, user),
        )


def _failed(debate: str, seat: str | None = None) -> int:
    """The seat's turns (any seat's when None) the runner failed ``AGENT_OFFLINE``."""
    sql = (
        "SELECT count(*) FROM agents_debate.events WHERE debate_id = %s"
        " AND type = 'speech.failed' AND payload->>'code' = 'AGENT_OFFLINE'"
    )
    return (one(sql, debate) if seat is None else one(sql + " AND seat_id = %s", debate, seat))[0]


def test_in_a_runner_s_transaction_a_departed_holder_s_turns_fail_and_a_member_s_waits():
    owner, member, departed, stranger = new_user(), new_user(), new_user(), new_user()
    tenant, elsewhere = make_team(owner, member, departed), make_team(stranger)
    with connect("owner") as conn:
        debate = _held_debate(conn, tenant, owner)
        other = _held_debate(conn, elsewhere, stranger)
        seats = {
            "offered": _human_seat(conn, tenant, debate, 0, departed),
            "claimed": _human_seat(conn, tenant, debate, 1, departed),
            "mine": _human_seat(conn, tenant, debate, 2, member),
            "nobody": _human_seat(conn, tenant, debate, 3, None),
        }
        turns = {
            "offered": _turn(conn, tenant, debate, seats["offered"], "offered", None),
            "claimed": _turn(conn, tenant, debate, seats["claimed"], "claimed", departed),
            "mine": _turn(conn, tenant, debate, seats["mine"], "claimed", member),
            "nobody": _turn(conn, tenant, debate, seats["nobody"], "offered", None),
        }
    _end_membership(tenant, departed)

    with connect("AD_RUNNER_DSN") as runner:  # the lease's context: the debate's workspace
        runner.execute(
            "SELECT agents_debate.ad_set_runner_context(%s, %s, %s)", (debate, RUNNER, EPOCH)
        )
        assert _unheld(runner, turns["offered"], "human") == GONE
        assert _unheld(runner, turns["claimed"], "human") == GONE
        assert _unheld(runner, turns["mine"], "human") is None  # a member keeps the whole deadline
        assert _unheld(runner, turns["nobody"], "human") == NOBODY
        assert _unheld(runner, turns["offered"], "connected") is None  # other kinds: no holder
        # The lookup itself: true for a held seat whose holder is gone, false for a seat nobody
        # holds, which has no holder who could leave.
        left = "SELECT agents_debate.ad_seat_holder_left(%s)"
        assert runner.execute(left, (seats["offered"],)).fetchone() == (True,)
        assert runner.execute(left, (seats["nobody"],)).fetchone() == (False,)
        assert _left_turn(runner, turns["offered"], True) is True
        assert (
            _left_turn(runner, turns["claimed"], True) is True
        )  # the claim was the former member's
        assert _left_turn(runner, turns["mine"], False) is False
        assert _left_turn(runner, turns["nobody"], False) is True
        rows = {
            name: runner.execute(
                "SELECT status, error_code FROM agents_debate.turns WHERE id = %s", (turn,)
            ).fetchone()
            for name, turn in turns.items()
        }
    assert rows == {
        "offered": ("offered", "AGENT_OFFLINE"),
        "claimed": ("offered", "AGENT_OFFLINE"),
        "mine": ("claimed", None),
        "nobody": ("offered", "AGENT_OFFLINE"),
    }

    with connect("AD_RUNNER_DSN") as runner:
        runner.execute(
            "SELECT agents_debate.ad_set_runner_context(%s, %s, %s)", (other, RUNNER, EPOCH)
        )
        # Another workspace's context: the same seat, and the lookup answers nothing.
        assert runner.execute(
            "SELECT agents_debate.ad_seat_holder_left(%s)", (seats["offered"],)
        ).fetchone() == (None,)


def _debate_with_a_given_seat(api, host, team: str, topic: str) -> tuple[str, str, Person]:
    """A running debate whose human seat is a new member's; ``(debate, seat, that member)``."""
    given = person()  # this test's own member: the room's stays for the tests after it
    join(host, team, given)
    body = {"topic": topic, "start": True,
            "seats": [{"name": "Lin", "stance": "support", "kind": "human"},
                      {"name": "Bo", "stance": "oppose", "kind": "claude_code"}],
            "config": {"rounds": 3, "web_search": False}}  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(host.token)).json()
    debate, seat = made["id"], next(s["id"] for s in made["seats"] if s["name"] == "Lin")
    handed = api.put(f"/ad/v1/w/{team}/debates/{debate}/seats/{seat}/assignee",
                     json={"user_id": given.user_id}, headers=auth(host.token))  # fmt: skip
    assert handed.status_code == 200, handed.text
    return debate, seat, given


def test_a_member_removed_outside_agents_debate_loses_their_offered_turn_at_once(room, tmp_path):
    """The membership ends where agents-debate never hears of it. The seat keeps its holder, and
    the runner fails the seat's offered turn within seconds, not after its 900 s deadline."""
    api, a, _b, team = room
    debate, seat, gone = _debate_with_a_given_seat(
        api, a, team, "Who speaks after a member leaves elsewhere?"
    )
    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log")
    try:
        wait_until(lambda: events(debate, "turn.offered") == 1, 60, "the human seat's turn")
        _end_membership(team, gone.user_id)
        # At least one failure, not exactly one: the holder stays gone, so each later round of the
        # seat fails at once too, the next about half a second after this one.
        wait_until(lambda: _failed(debate, seat) >= 1, 30, "the turn of the gone holder to fail")
    finally:
        api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(a.token))
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    assert one("SELECT user_id FROM agents_debate.seats WHERE id = %s", seat) == (gone.user_id,)
    assert one(
        "SELECT count(*) FROM agents_debate.events WHERE debate_id = %s AND type = 'seat.assigned'"
        " AND seat_id = %s AND payload->>'user_id' IS NULL", debate, seat,
    ) == (0,)  # nothing freed the seat: the runner knew by the lookup alone  # fmt: skip
    # By round and attempt: the seat's first turn. A later one fails the same way, but was never
    # offered, so it carries no deadline.
    turn = one(
        "SELECT t.status, t.error_code, now() < t.deadline_at FROM agents_debate.turns t"
        " JOIN agents_debate.seats s ON s.id = t.seat_id WHERE t.debate_id = %s AND s.name = 'Lin'"
        " ORDER BY t.round, t.attempt",
        debate,
    )  # fmt: skip
    assert turn == ("failed", "AGENT_OFFLINE", True)  # long before its deadline


def test_the_turn_a_departed_member_had_claimed_fails_at_once_too(room, tmp_path):
    """The member takes the turn, and the membership ends while they hold the claim: their answer
    could never pass the store's gate, so the turn fails within seconds, not at its deadline."""
    api, a, _b, team = room
    debate, seat, gone = _debate_with_a_given_seat(
        api, a, team, "Who speaks after a claimant leaves?"
    )
    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log")
    try:
        wait_until(lambda: events(debate, "turn.offered") == 1, 60, "the human seat's turn")
        mine = take(api, team, gone.token, debate_id=debate, seat_id=seat)
        assert mine.status_code == 200, mine.text
        _end_membership(team, gone.user_id)
        # At least one, as above: the seat's later rounds fail at once too.
        wait_until(
            lambda: _failed(debate, seat) >= 1, 30, "the claimed turn of the gone holder to fail"
        )
    finally:
        api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(a.token))
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    # The seat's first turn, by round and attempt, as above.
    turn = one(
        "SELECT t.status, t.error_code, now() < t.deadline_at FROM agents_debate.turns t"
        " JOIN agents_debate.seats s ON s.id = t.seat_id WHERE t.debate_id = %s AND s.name = 'Lin'"
        " ORDER BY t.round, t.attempt",
        debate,
    )  # fmt: skip
    assert turn == ("failed", "AGENT_OFFLINE", True)  # long before its deadline
