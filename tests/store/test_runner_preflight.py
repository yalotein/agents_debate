"""The runner's store check on the gate's throwaway database (gate tier 2; I-059).

``store.preflight()`` asks the database for what the runner needs, the privilege to use schema
``agents_debate``, never for the schema's name. The name stays visible to every role that may
connect, so a role without that privilege passed the old check and failed later with a raw
error. Here a throwaway role that may connect and may not use the schema is refused by the cause's
name; the runner's own role passes; and the same question about a schema that is not there
answers nothing, which the check reports as a missing schema.
"""

from __future__ import annotations

import os
import uuid

import pytest

from tests.tier2 import OWNER_DSN, requires_tier2

pytestmark = requires_tier2
psycopg = pytest.importorskip("psycopg", reason="the runner's store is Postgres")

from psycopg import sql  # noqa: E402

from agents_debate.runner import store  # noqa: E402
from tests.store.support import connect  # noqa: E402


def test_the_check_refuses_a_role_that_cannot_use_the_schema_by_the_cause(monkeypatch):
    question = "SELECT has_schema_privilege(current_user, to_regnamespace(%s), 'USAGE')"
    with connect("owner") as owner:
        database = owner.info.dbname
        assert owner.execute(question, ("agents_debate",)).fetchone() == (True,)
        assert owner.execute(question, ("no_such_schema_" + uuid.uuid4().hex[:8],)).fetchone() == (
            None,
        )
    # The runner's own role, as the gate provisioned it, passes the check.
    monkeypatch.setenv("AD_RUNNER_DSN", os.environ["AD_RUNNER_DSN"])
    assert store.preflight() is None

    # A role that may connect to the database and may not use the schema.
    role, password = f"gap_runner_{uuid.uuid4().hex[:8]}", f"throwaway-{uuid.uuid4().hex}"
    with connect("owner") as owner:
        owner.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(role), sql.Literal(password)
            )
        )
        owner.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(database), sql.Identifier(role)
            )
        )
    dsn = psycopg.conninfo.make_conninfo(OWNER_DSN, user=role, password=password)
    try:
        with psycopg.connect(dsn, connect_timeout=5, autocommit=True) as conn:
            # What the old check asked: the schema's name, visible to this role all the same.
            assert conn.execute(
                "SELECT to_regnamespace('agents_debate') IS NOT NULL"
            ).fetchone() == (True,)
            assert conn.execute(
                "SELECT has_schema_privilege(current_user, 'agents_debate', 'USAGE')"
            ).fetchone() == (False,)
        monkeypatch.setenv("AD_RUNNER_DSN", dsn)
        assert store.preflight() == "schema_denied"
    finally:
        with connect("owner") as owner:  # the role goes with the grant it was given
            owner.execute(
                sql.SQL("REVOKE ALL ON DATABASE {} FROM {}").format(
                    sql.Identifier(database), sql.Identifier(role)
                )
            )
            owner.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
