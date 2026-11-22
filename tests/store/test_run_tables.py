"""Migration 0002 on a real Postgres (rescue row 5.1; design 10 section 3, ruling F28).

The keys that make "once" true hold for the API role inside its own workspace: a seat has one
open turn, a speech is accepted once per seat, round and stage, a turn cannot name a seat of
another debate, and a retried intervention is one row. The API cannot read the engine
snapshot or write a result. A refused gate leaves one ``tenant.denied`` row a minute, written
through the definer ``ad_audit_denied``, which only the workspace's owners can read; a user gets
at most 10 such rows a minute in all, and a workspace id AM never makes leaves none (F32).
Gate tier 2 only.
"""

import pytest
from psycopg import errors

from agents_debate import db
from agents_debate.errors import ApiError
from tests.store.support import connect, gate, make_debate, make_team, new_user
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


@pytest.fixture
def team():
    owner, member = new_user(), new_user()
    return make_team(owner, member), owner, member


def add_seat(conn, tenant: str, debate: str, position: int) -> str:
    row = conn.execute(
        "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, kind)"
        " VALUES (%s, %s, %s, %s, 'support', 'connected') RETURNING id::text",
        (tenant, debate, position, f"Seat {position}"),
    ).fetchone()
    return row[0]


def add_turn(conn, tenant: str, debate: str, seat: str, status: str, attempt: int = 1) -> None:
    conn.execute(
        "INSERT INTO agents_debate.turns (tenant, debate_id, seat_id, round, stage, attempt, status)"
        " VALUES (%s, %s, %s, 1, 'opening', %s, %s)",
        (tenant, debate, seat, attempt, status),
    )


def refused(conn, sql: str, params, error) -> None:
    with pytest.raises(error), conn.transaction():  # a savepoint keeps the outer transaction
        conn.execute(sql, params)


def test_the_keys_that_make_once_true(team):
    tenant, owner, _ = team
    debate, other = make_debate(tenant, owner), make_debate(tenant, owner)
    with connect("AD_DSN") as conn:
        gate(conn, tenant, owner)
        seat, foreign_seat = add_seat(conn, tenant, debate, 0), add_seat(conn, tenant, other, 0)
        add_turn(conn, tenant, debate, seat, "offered")
        turn = "INSERT INTO agents_debate.turns (tenant, debate_id, seat_id, round, stage, attempt,"
        turn += " status) VALUES (%s, %s, %s, 1, 'opening', %s, %s)"
        refused(conn, turn, (tenant, debate, seat, 2, "pending"), errors.UniqueViolation)
        conn.execute(
            "UPDATE agents_debate.turns SET status = 'accepted' WHERE seat_id = %s", (seat,)
        )
        refused(conn, turn, (tenant, debate, seat, 2, "accepted"), errors.UniqueViolation)
        refused(
            conn, turn, (tenant, debate, foreign_seat, 1, "pending"), errors.ForeignKeyViolation
        )
        post = (
            "INSERT INTO agents_debate.interventions (tenant, debate_id, user_id, text,"
            " idempotency_key) VALUES (%s, %s, %s, 'Why?', 'k1')"
        )
        conn.execute(post, (tenant, debate, owner))
        refused(conn, post, (tenant, debate, owner), errors.UniqueViolation)
        refused(
            conn,
            "SELECT engine_state FROM agents_debate.debates WHERE id = %s",
            (debate,),
            errors.InsufficientPrivilege,
        )
        refused(
            conn,
            "INSERT INTO agents_debate.results (debate_id, tenant, document) VALUES (%s, %s, '{}')",
            (debate, tenant),
            errors.InsufficientPrivilege,
        )


def denials(tenant: str, user: str) -> int:
    with connect("owner") as conn:
        row = conn.execute(
            "SELECT count(*) FROM agents_debate.audit_log"
            " WHERE tenant = %s AND actor_user_id = %s AND action = 'tenant.denied'",
            (tenant, user),
        ).fetchone()
    return row[0]


def test_a_refused_gate_writes_one_denial_a_minute_that_only_owners_read(team):
    tenant, owner, member = team
    outsider = new_user()
    for _ in range(2):
        with pytest.raises(ApiError) as refusal, db.tenant(tenant, outsider):
            pass
        assert refusal.value.code == "WORKSPACE_NOT_AVAILABLE"
    assert denials(tenant, outsider) == 1
    with connect("AD_DSN") as conn:
        for user, seen in ((owner, 1), (member, 0)):
            gate(conn, tenant, user)
            read = "SELECT count(*) FROM agents_debate.audit_log WHERE action = 'tenant.denied'"
            assert conn.execute(read).fetchone() == (seen,)
            conn.commit()


def test_the_definer_records_only_a_real_refusal(team):
    tenant, owner, member = team
    stranger = new_user()
    with connect("AD_DSN") as conn:
        call = "SELECT agents_debate.ad_audit_denied(%s, %s)"
        assert conn.execute(call, (tenant, member)).fetchone() == (False,)  # a member
        assert conn.execute(call, (owner, owner)).fetchone() == (False,)  # own workspace
        assert conn.execute(call, (owner, stranger)).fetchone() == (True,)  # someone else's
        assert conn.execute(call, ("x" * 129, stranger)).fetchone() == (False,)
    assert denials(tenant, member) == 0
    assert denials(owner, stranger) == 1


def test_the_denials_of_one_user_stop_at_ten_a_minute_across_workspaces():
    """F32: a fresh workspace id per request cannot flood tenant.denied."""
    stranger = new_user()
    with connect("AD_DSN") as conn:
        call = "SELECT agents_debate.ad_audit_denied(%s, %s)"
        wrote = [conn.execute(call, (new_user(), stranger)).fetchone()[0] for _ in range(12)]
        conn.commit()
    assert wrote == [True] * 10 + [False] * 2


def test_a_malformed_workspace_id_is_refused_with_no_denial(api_person):
    api, who = api_person
    for ws in ("team_b", "team_" + "f" * 31, "no space"):
        got = api.get(f"/ad/v1/w/{ws}/debates", headers={"Authorization": f"Bearer {who.token}"})
        assert (got.status_code, got.json()["error"]["code"]) == (404, "WORKSPACE_NOT_AVAILABLE")
    with connect("owner") as conn:
        row = conn.execute(
            "SELECT count(*) FROM agents_debate.audit_log WHERE actor_user_id = %s",
            (who.user_id,),
        ).fetchone()
    assert row == (0,)


@pytest.fixture
def api_person():
    from fastapi.testclient import TestClient

    from agents_debate.faces.http import create_app
    from tests.service.support import person

    with TestClient(create_app()) as client:
        yield client, person()
