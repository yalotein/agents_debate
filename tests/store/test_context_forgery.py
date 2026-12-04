"""The tenant context cannot be forged (ruling B6; design 10 section 2, design 12 section 3.1).

Policies read a row in ``agents_debate.ad_context`` that only the definer gate
``ad_set_context`` writes, keyed by backend pid and transaction id. A runtime role that sets a
session variable, writes the table, or skips the gate reads zero rows. Gate tier 2 only.
"""

import psycopg
import pytest
from psycopg import errors

from tests.store.support import connect, count_debates, gate, make_debate, make_team, new_user
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

RAW_SETTINGS = ("ad.tenant", "ad.user", "ad.role", "ad.workspace")


@pytest.fixture
def team():
    """A team with one owner, one member and one debate."""
    owner, member = new_user(), new_user()
    tenant = make_team(owner, member)
    make_debate(tenant, owner)
    return tenant, owner, member


def forge(conn: psycopg.Connection, tenant: str, user: str) -> None:
    for name in RAW_SETTINGS:
        value = user if name == "ad.user" else "owner" if name == "ad.role" else tenant
        conn.execute("SELECT set_config(%s, %s, false)", (name, value))


@pytest.mark.parametrize("role_dsn", ["AD_DSN", "AD_RUNNER_DSN"])
def test_a_raw_set_config_reads_zero_rows(team, role_dsn):
    # The wave check: as the app role (and the runner with no lease), a raw set_config
    # naming a real workspace and member changes nothing.
    tenant, owner, _ = team
    with connect(role_dsn) as conn:
        forge(conn, tenant, owner)
        assert count_debates(conn) == 0


def test_the_gate_opens_one_workspace_for_one_transaction(team):
    tenant, _, member = team
    other = make_team(new_user())
    make_debate(other, "someone")
    with connect("AD_DSN") as conn:
        assert gate(conn, tenant, member) == "member"
        assert count_debates(conn) == 1  # this team's debate, not the other team's
        conn.commit()
        assert count_debates(conn) == 0  # same connection, next transaction: no context


def test_the_runner_cannot_call_the_gate(team):
    tenant, owner, _ = team
    with connect("AD_RUNNER_DSN") as conn:
        with pytest.raises(errors.InsufficientPrivilege):
            gate(conn, tenant, owner)


@pytest.mark.parametrize("role_dsn", ["AD_DSN", "AD_RUNNER_DSN"])
def test_runtime_roles_cannot_write_the_context_table(team, role_dsn):
    tenant, owner, _ = team
    with connect(role_dsn) as conn:
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute(
                "INSERT INTO agents_debate.ad_context VALUES"
                " (pg_backend_pid(), txid_current(), %s, %s, 'owner')",
                (tenant, owner),
            )


def test_a_removed_member_is_refused_on_the_next_transaction(team):
    tenant, _, member = team
    with connect("AD_DSN") as conn:
        assert gate(conn, tenant, member) == "member"
        conn.commit()
        with connect("owner") as owner_conn:
            owner_conn.execute(
                "DELETE FROM agents_memory.memberships WHERE tenant = %s AND user_id = %s",
                (tenant, member),
            )
        with pytest.raises(errors.InsufficientPrivilege) as refused:
            gate(conn, tenant, member)
        assert refused.value.sqlstate == "42501"


def test_an_archived_team_is_refused(team):
    tenant, owner, _ = team
    with connect("owner") as owner_conn:
        owner_conn.execute(
            "UPDATE agents_memory.teams SET archived_at = now() WHERE tenant = %s", (tenant,)
        )
    with connect("AD_DSN") as conn:
        with pytest.raises(errors.InsufficientPrivilege):
            gate(conn, tenant, owner)


def test_a_personal_workspace_belongs_to_its_user_only():
    user, stranger = new_user(), new_user()
    make_debate(user, user)
    with connect("AD_DSN") as conn:
        assert gate(conn, user, user) == "owner"
        assert count_debates(conn) == 1
        conn.commit()
        for tenant, caller in ((user, stranger), ("", ""), (f"team_{user}", user)):
            with pytest.raises(errors.InsufficientPrivilege):
                gate(conn, tenant, caller)
            conn.rollback()


def test_the_app_cannot_write_into_another_workspace(team):
    tenant, owner, _ = team
    other = make_team(new_user())
    other_debate = make_debate(other, "someone")
    with connect("AD_DSN") as conn:
        gate(conn, tenant, owner)
        with pytest.raises(errors.InsufficientPrivilege):  # WITH CHECK of policy T
            conn.execute(
                "INSERT INTO agents_debate.debates (tenant, topic, created_by)"
                " VALUES (%s, 'x', %s)",
                (other, owner),
            )
        conn.rollback()
        gate(conn, tenant, owner)
        with pytest.raises(errors.ForeignKeyViolation):  # a seat on the other team's debate
            conn.execute(
                "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, kind)"
                " VALUES (%s, %s, 0, 'A', 'support', 'human')",
                (tenant, other_debate),
            )


def test_the_app_cannot_call_the_membership_lookup(team):
    tenant, owner, _ = team
    with connect("AD_DSN") as conn:
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("SELECT agents_memory.am_member_role(%s, %s)", (tenant, owner))
