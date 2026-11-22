"""The API's connection to the tenant store: role ``ad_app`` through ``AD_DSN``.

Every request that reads or writes debate rows runs in one transaction that starts with the
gate ``agents_debate.ad_set_context(workspace, user)`` (design 10 section 2, step 4). The gate
checks live membership with no cache; a refusal (42501) is ``WORKSPACE_NOT_AVAILABLE``, and
its ``tenant.denied`` audit row is written through the definer ``ad_audit_denied`` (ruling F28).
The context row dies with the transaction, so the next one on the same connection sees nothing.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg

from .errors import ApiError

CONNECT_TIMEOUT = 5
logger = logging.getLogger(__name__)


def connect() -> psycopg.Connection:
    """A new ``ad_app`` connection; ``STORE_UNAVAILABLE`` when the store does not answer."""
    dsn = os.environ.get("AD_DSN", "").strip()
    if not dsn:
        raise ApiError("STORE_UNAVAILABLE", {"reason": "not_configured"})
    try:
        # shortcut: one connection per request; add a pool when a load test asks for one.
        return psycopg.connect(dsn, connect_timeout=CONNECT_TIMEOUT)
    except psycopg.OperationalError:
        raise ApiError("STORE_UNAVAILABLE") from None


@contextmanager
def tenant(workspace: str, user_id: str) -> Iterator[tuple[psycopg.Connection, str]]:
    """One transaction scoped to ``workspace``; yields ``(connection, role)``. Commits on exit."""
    conn = connect()
    try:
        with conn:
            try:
                row = conn.execute(
                    "SELECT agents_debate.ad_set_context(%s, %s)", (workspace, user_id)
                ).fetchone()
            except psycopg.errors.InsufficientPrivilege:
                conn.rollback()
                _audit_denied(conn, workspace, user_id)
                raise ApiError("WORKSPACE_NOT_AVAILABLE") from None
            assert row is not None
            yield conn, row[0]
    except psycopg.OperationalError:  # timeouts and lost connections included
        raise ApiError("STORE_UNAVAILABLE") from None


def _audit_denied(conn: psycopg.Connection, workspace: str, user_id: str) -> None:
    """Record the refusal in its own transaction; a failure here never hides the refusal."""
    try:
        conn.execute("SELECT agents_debate.ad_audit_denied(%s, %s)", (workspace, user_id))
        conn.commit()
    except psycopg.Error as exc:
        logger.warning("tenant.denied not recorded: %s", type(exc).__name__)


def seat_token(digest: str, turn_call: bool) -> tuple | None:
    """``(agent_id, workspace, owner)`` of a live seat token, through the definer lookup; a
    refused use is audited there, in this short transaction of its own (B5)."""
    try:
        with connect() as conn:
            return conn.execute(
                "SELECT agent_id, tenant, owner_user_id"
                " FROM agents_debate.ad_seat_token_lookup(%s, %s)",
                (digest, turn_call),
            ).fetchone()
    except psycopg.OperationalError:
        raise ApiError("STORE_UNAVAILABLE") from None
