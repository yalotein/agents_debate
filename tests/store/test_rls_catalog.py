"""The Postgres catalogue proves the tenant store is bound (design 12 sections 3.2 and 3.3).

Modelled on agents_memory's own catalogue test. Fails when a debate table outside the exempt
set has row-level security off or forced, or no policy for both runtime roles; when a runtime
role is a superuser, bypasses RLS, owns an object, or holds any grant on a memory table or an
exempt table; when events, audit_log or results can be changed; when the API can read the engine
snapshot or write the runner's lease; when a function in the schema is not a definer with a
pinned search_path; or when the role limits of ruling B13 are missing.
Gate tier 2 only.
"""

import pytest

from agents_debate.provision import LIMITS, LOOKUP
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

RUNTIME = ("ad_app", "ad_runner")
EXEMPT = {"runners", "schema_migrations", "ad_context"}
TENANT_TABLES = {
    *("debates", "seats", "events", "audit_log"),  # Wave 4
    *("turns", "interventions", "agents", "seat_tokens", "results"),  # Wave 5
    *("claims", "replies", "questions", "blind_spots"),  # Wave 7
    "bridge_bindings",  # Wave 10
}
RUNNER_ONLY = ("engine_state", "runner_id", "lease_until", "lease_epoch", "reclaims")
ALL_PRIVILEGES = "SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER"


@pytest.fixture(scope="module")
def owner():
    with connect("owner") as conn:
        yield conn


def rows(conn, query, *params):
    return conn.execute(query, params).fetchall()


def test_every_tenant_table_enables_rls_and_never_forces_it(owner):
    tables = rows(
        owner,
        "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity FROM pg_class c"
        " JOIN pg_namespace n ON n.oid = c.relnamespace"
        " WHERE n.nspname = 'agents_debate' AND c.relkind IN ('r', 'p')",
    )
    names = {name for name, _, _ in tables}
    assert TENANT_TABLES <= names
    assert {name for name, enabled, _ in tables if not enabled} <= EXEMPT
    assert [name for name, _, forced in tables if forced] == []


def test_every_tenant_table_has_a_policy_for_both_runtime_roles(owner):
    covered = dict(
        rows(
            owner,
            "SELECT tablename, array_agg(DISTINCT r::text) FROM pg_policies, unnest(roles) r"
            " WHERE schemaname = 'agents_debate' GROUP BY tablename",
        )
    )
    enabled = {
        name
        for (name,) in rows(
            owner,
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'agents_debate' AND c.relrowsecurity",
        )
    }
    for table in enabled:
        assert set(RUNTIME) <= set(covered.get(table, [])), table


def test_no_policy_reads_a_session_setting(owner):
    assert (
        rows(
            owner,
            "SELECT tablename FROM pg_policies WHERE schemaname = 'agents_debate'"
            " AND coalesce(qual, '') || coalesce(with_check, '') ILIKE %s",
            "%current_setting%",
        )
        == []
    )


@pytest.mark.parametrize("role", (*RUNTIME, "ad_migrate"))
def test_no_debate_role_is_superuser_or_bypasses_rls(owner, role):
    assert rows(owner, "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = %s", role) == [
        (False, False)
    ]


@pytest.mark.parametrize("role", RUNTIME)
def test_runtime_roles_own_nothing(owner, role):
    assert rows(owner, "SELECT relname FROM pg_class WHERE relowner = %s::regrole", role) == []
    assert rows(owner, "SELECT proname FROM pg_proc WHERE proowner = %s::regrole", role) == []
    assert rows(owner, "SELECT nspname FROM pg_namespace WHERE nspowner = %s::regrole", role) == []


@pytest.mark.parametrize("role", RUNTIME)
def test_runtime_roles_hold_no_grant_on_memory_or_exempt_tables(owner, role):
    granted = rows(
        owner,
        "SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
        " WHERE c.relkind IN ('r', 'p', 'v', 'm', 'S')"
        " AND (n.nspname = 'agents_memory'"
        "      OR (n.nspname = 'agents_debate' AND c.relname = ANY(%s)))"
        " AND has_table_privilege(%s, c.oid, %s)",
        sorted(EXEMPT),
        role,
        ALL_PRIVILEGES,
    )
    assert granted == []
    assert rows(
        owner,
        "SELECT has_schema_privilege(%s, 'agents_memory', 'USAGE'),"
        " has_function_privilege(%s, %s, 'EXECUTE')",
        role,
        role,
        LOOKUP,
    ) == [(False, False)]


@pytest.mark.parametrize("table", ["events", "audit_log", "results"])
@pytest.mark.parametrize("role", RUNTIME)
def test_events_audit_log_and_results_are_append_only(owner, role, table):
    assert rows(
        owner,
        "SELECT has_table_privilege(%s, %s, 'UPDATE, DELETE, TRUNCATE')",
        role,
        f"agents_debate.{table}",
    ) == [(False,)]


@pytest.mark.parametrize("column", RUNNER_ONLY)
def test_the_api_cannot_read_the_snapshot_or_write_the_lease(owner, column):
    assert rows(
        owner,
        "SELECT has_column_privilege('ad_app', 'agents_debate.debates', %s, 'SELECT'),"
        " has_column_privilege('ad_app', 'agents_debate.debates', %s, 'INSERT, UPDATE'),"
        " has_column_privilege('ad_runner', 'agents_debate.debates', %s, 'SELECT, UPDATE')",
        column,
        column,
        column,
    ) == [(column != "engine_state", False, True)]


def test_every_function_is_a_definer_with_a_pinned_search_path(owner):
    functions = rows(
        owner,
        "SELECT p.proname, p.prosecdef, p.proconfig FROM pg_proc p"
        " JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'agents_debate'",
    )
    names = {f[0] for f in functions}
    assert {"ad_set_context", "ad_tenant", "ad_user", "ad_role", "ad_audit_denied"} <= names
    for name, definer, config in functions:
        assert definer and "search_path=pg_catalog, pg_temp" in (config or []), name


def test_only_the_app_may_call_the_gate_and_only_ad_migrate_the_lookup(owner):
    gate = "agents_debate.ad_set_context(text,text)"
    assert rows(
        owner,
        "SELECT has_function_privilege('ad_app', %s, 'EXECUTE'),"
        " has_function_privilege('ad_runner', %s, 'EXECUTE'),"
        " has_function_privilege('ad_migrate', %s, 'EXECUTE')",
        gate,
        gate,
        LOOKUP,
    ) == [(True, False, True)]


def test_only_the_app_may_record_a_refusal(owner):
    denied = "agents_debate.ad_audit_denied(text,text)"
    assert rows(
        owner,
        "SELECT has_function_privilege('ad_app', %s, 'EXECUTE'),"
        " has_function_privilege('ad_runner', %s, 'EXECUTE')",
        denied,
        denied,
    ) == [(True, False)]


def test_only_the_runner_may_ask_whether_a_seat_s_holder_is_still_a_member(owner):
    """ADFIX-3-1: the runner's wait on a human turn asks it once per look (migration 0008). The
    API frees the seats itself at members.remove and holds no way to ask."""
    left = "agents_debate.ad_seat_holder_left(uuid)"
    assert rows(
        owner,
        "SELECT has_function_privilege('ad_app', %s, 'EXECUTE'),"
        " has_function_privilege('ad_runner', %s, 'EXECUTE'),"
        " has_function_privilege('ad_migrate', %s, 'EXECUTE')",
        left,
        left,
        left,
    ) == [(False, True, True)]


def test_only_the_runner_may_claim_a_debate(owner):
    """The final review remainder, I-077: migration 0009 defined the claim again, with the
    workspace's running cap in it. EXECUTE stays ad_runner's alone: CREATE OR REPLACE kept the
    grants, and the migration writes them again."""
    claim = "agents_debate.ad_claim_debate(text,text[],integer)"
    assert rows(
        owner,
        "SELECT has_function_privilege('ad_app', %s, 'EXECUTE'),"
        " has_function_privilege('ad_runner', %s, 'EXECUTE'),"
        " has_function_privilege('ad_migrate', %s, 'EXECUTE')",
        claim,
        claim,
        claim,
    ) == [(False, True, True)]


@pytest.mark.parametrize("role", sorted(LIMITS))
def test_runtime_roles_carry_their_limits(owner, role):
    connections, statement, lock, idle = LIMITS[role]
    [(limit, config)] = rows(
        owner, "SELECT rolconnlimit, rolconfig FROM pg_roles WHERE rolname = %s", role
    )
    assert limit == connections
    assert {
        f"statement_timeout={statement}",
        f"lock_timeout={lock}",
        f"idle_in_transaction_session_timeout={idle}",
    } <= set(config or [])
