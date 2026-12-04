"""Connections and seed rows for the tenant-store tests on the gate's throwaway database.

The owner DSN is the throwaway superuser: it seeds agents_memory teams and debate rows
directly (it is not bound by row-level security). The runtime roles connect with the DSNs
scripts/secrets.sh built.
"""

import os
import uuid

import psycopg

from tests.tier2 import OWNER_DSN, throwaway


def connect(name: str) -> psycopg.Connection:
    """Connect with the DSN in env var ``name`` (``owner`` = the throwaway owner DSN)."""
    dsn = OWNER_DSN if name == "owner" else os.environ[name]
    assert throwaway(dsn), name
    return psycopg.connect(dsn, connect_timeout=5)


def new_user() -> str:
    return f"u_{uuid.uuid4().hex[:16]}"


def make_team(*members: str) -> str:
    """A live team whose first member is its owner; returns the tenant id."""
    tenant = f"team_{uuid.uuid4().hex}"
    with connect("owner") as conn:
        conn.execute(
            "INSERT INTO agents_memory.teams (tenant, created_by) VALUES (%s, %s)",
            (tenant, members[0]),
        )
        for index, user in enumerate(members):
            conn.execute(
                "INSERT INTO agents_memory.memberships (tenant, user_id, role, created_by)"
                " VALUES (%s, %s, %s, %s)",
                (tenant, user, "owner" if index == 0 else "member", members[0]),
            )
    return tenant


def make_debate(tenant: str, created_by: str) -> str:
    with connect("owner") as conn:
        row = conn.execute(
            "INSERT INTO agents_debate.debates (tenant, topic, created_by)"
            " VALUES (%s, 'Seed topic', %s) RETURNING id::text",
            (tenant, created_by),
        ).fetchone()
    assert row
    return row[0]


def count_debates(conn: psycopg.Connection) -> int:
    row = conn.execute("SELECT count(*) FROM agents_debate.debates").fetchone()
    assert row
    return row[0]


def gate(conn: psycopg.Connection, tenant: str, user: str) -> str:
    row = conn.execute("SELECT agents_debate.ad_set_context(%s, %s)", (tenant, user)).fetchone()
    assert row
    return row[0]
