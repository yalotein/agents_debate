"""Gate tier 2 stands up what Wave 4 builds on (plan row 4.6).

A throwaway Postgres with agents_memory migrated, its platform on loopback, and the
debate roles' DSNs built by scripts/secrets.sh. Runs only under
``scripts/gate_local.sh --tier 2``; prints ``SKIPPED: AGENTS_MEMORY_TEST_QA_DSN`` elsewhere.
"""

import os

import httpx

from tests.tier2 import OWNER_DSN, PLATFORM_URL, requires_tier2, throwaway

pytestmark = requires_tier2


def test_platform_is_ready_and_refuses_an_anonymous_caller():
    # /ready fails closed unless row-level security binds the runtime role.
    assert httpx.get(f"{PLATFORM_URL}/ready", timeout=5).status_code == 200
    assert httpx.get(f"{PLATFORM_URL}/am/v1/me", timeout=5).status_code == 401


def test_membership_lookup_exists_and_the_runtime_role_cannot_call_it():
    import psycopg

    assert throwaway(OWNER_DSN)
    lookup = "agents_memory.am_member_role(text,text)"
    with psycopg.connect(OWNER_DSN, connect_timeout=5) as conn:
        row = conn.execute(
            "SELECT to_regprocedure(%s) IS NOT NULL,"
            " has_function_privilege('am_app', %s, 'EXECUTE')",
            (lookup, lookup),
        ).fetchone()
    assert row == (True, False)


def test_secrets_loader_points_each_debate_role_at_the_throwaway_database():
    for name, role in (
        ("AD_DSN", "ad_app"),
        ("AD_RUNNER_DSN", "ad_runner"),
        ("AD_MIGRATE_DSN", "ad_migrate"),
    ):
        dsn = os.environ[name]
        assert throwaway(dsn) and dsn.startswith(f"postgresql://{role}:"), name
