"""``agents-debate migrate``: apply the packaged SQL migrations of schema ``agents_debate``.

Runs as ``ad_migrate`` through ``AD_MIGRATE_DSN`` (built by scripts/secrets.sh), after
``agents-debate provision``. Every pending ``migrations/*.sql`` file, in name order, runs in
one transaction and is recorded in ``agents_debate.schema_migrations``, so a re-run is a
no-op. It refuses any role that does not own the schema: the definer gate must be owned by
``ad_migrate`` (design 12 section 3.1). Rollback twins sit in ``migrations/rollback/`` and
are run by hand.
"""

from __future__ import annotations

import os
import re
import sys
from importlib.resources import files

import psycopg
from psycopg import sql

SCHEMA = "agents_debate"


def discover() -> dict[str, str]:
    """Migration file name -> SQL, in name order. An install that ships none is broken."""
    folder = files("agents_debate").joinpath("migrations")
    found = {r.name: r.read_text() for r in folder.iterdir() if r.name.endswith(".sql")}
    if not found:
        raise RuntimeError("agents_debate ships no migrations/*.sql; the install is broken")
    return dict(sorted(found.items()))


def apply_migrations(dsn: str) -> list[str]:
    """Apply what is pending; return the names applied."""
    found = discover()
    dsn = re.sub(r"^(postgres(?:ql)?)\+\w+://", r"\1://", dsn)
    with psycopg.connect(dsn) as conn, conn.transaction():
        row = conn.execute(
            "SELECT pg_get_userbyid(nspowner) = current_user FROM pg_namespace WHERE nspname = %s",
            (SCHEMA,),
        ).fetchone()
        if not row or not row[0]:
            raise RuntimeError(
                f"schema {SCHEMA} is missing or not owned by this role: run "
                "`agents-debate provision`, then migrate with AD_MIGRATE_DSN (role ad_migrate)"
            )
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS {SCHEMA}.schema_migrations ("
            " filename text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        applied = {r[0] for r in conn.execute(f"SELECT filename FROM {SCHEMA}.schema_migrations")}
        pending = [name for name in found if name not in applied]
        for name in pending:
            conn.execute(found[name])  # no parameters: the whole file goes as one script
            conn.execute(f"INSERT INTO {SCHEMA}.schema_migrations (filename) VALUES (%s)", (name,))
        # The schema's comment names the newest file applied, so /ready and doctor can read it
        # as ad_app with no grant on schema_migrations (design 12 section 3.3).
        newest = max(applied | set(pending))
        conn.execute(
            sql.SQL("COMMENT ON SCHEMA {} IS {}").format(
                sql.Identifier(SCHEMA), sql.Literal(newest)
            )
        )
    return pending


def main(argv: list[str] | None = None) -> int:
    if argv:
        print(
            "usage: agents-debate migrate  (AD_MIGRATE_DSN comes from the environment)",
            file=sys.stderr,
        )
        return 2
    dsn = os.environ.get("AD_MIGRATE_DSN", "").strip()
    if not dsn:
        print(
            "migrate: error: AD_MIGRATE_DSN is not set (source scripts/secrets.sh)", file=sys.stderr
        )
        return 2
    try:
        applied = apply_migrations(dsn)
    except (RuntimeError, psycopg.Error) as exc:
        print(f"migrate: error: {exc}", file=sys.stderr)
        return 1
    for name in applied:
        print(f"applied {name}")
    if not applied:
        print("no pending migrations")
    return 0
