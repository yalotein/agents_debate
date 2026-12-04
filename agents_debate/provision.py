"""``agents-debate provision``: the debate roles, their limits, the schema and the two grants.

Run once by hand, and again after a password changes (it sets the passwords on every run)::

    AM_PG_OWNER_DSN=postgresql://<owner>:<password>@<host>:5432/agents_memory \\
        agents-debate provision

The owner DSN names agents_memory's database (the one with migration 0022 applied) and is
read from the environment of this one command, or typed at the prompt. It is never stored.
It must be a superuser or a role that may act as the three roles below. The passwords come
from ``AD_APP_PASSWORD``, ``AD_RUNNER_PASSWORD`` and ``AD_MIGRATE_PASSWORD`` (secrets.env).

* ``ad_migrate`` owns schema ``agents_debate`` and the context gate, and is the only debate
  role that may call ``agents_memory.am_member_role`` (design 12 section 3.1, ruling B13).
* ``ad_app`` (the API) and ``ad_runner`` (the runner) get statement, lock and idle timeouts
  and a connection limit, so a stuck debate cannot take the memory layer down (section 3.2).
  They get no grant in schema ``agents_memory``.

Passwords reach the server only as SCRAM-SHA-256 verifiers, so a statement log never holds
one. Every step is idempotent.
"""

from __future__ import annotations

import base64
import getpass
import hashlib
import hmac
import json
import os
import re
import sys

import psycopg
from psycopg import sql

from .i18n import Localized, reader_lang, tr

SCHEMA = "agents_debate"
LOOKUP = "agents_memory.am_member_role(text,text)"
PASSWORDS = {
    "ad_app": "AD_APP_PASSWORD",
    "ad_runner": "AD_RUNNER_PASSWORD",
    "ad_migrate": "AD_MIGRATE_PASSWORD",
}
#: role -> (CONNECTION LIMIT, statement_timeout, lock_timeout, idle_in_transaction timeout)
LIMITS = {
    "ad_app": (20, "5s", "2s", "10s"),
    "ad_runner": (10, "10s", "2s", "15s"),
}
_PASSWORD_RE = re.compile(r"^[A-Za-z0-9._~-]{16,128}$")  # secrets.sh puts it in a URL as is
_PLACEHOLDER_RE = re.compile(r"changeme|your-|<|example|placeholder", re.IGNORECASE)


def scram_sha256(password: str, *, salt: bytes | None = None, iterations: int = 4096) -> str:
    """The Postgres SCRAM-SHA-256 verifier of ``password`` (RFC 5802 and 7677)."""
    salt = os.urandom(16) if salt is None else salt
    salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    stored_key = hashlib.sha256(hmac.digest(salted, b"Client Key", "sha256")).digest()
    server_key = hmac.digest(salted, b"Server Key", "sha256")

    def b64(raw: bytes) -> str:
        return base64.b64encode(raw).decode()

    return f"SCRAM-SHA-256${iterations}:{b64(salt)}${b64(stored_key)}:{b64(server_key)}"


def read_settings(env: dict[str, str]) -> tuple[str, dict[str, str]]:
    """The owner DSN and the three passwords, or ``Localized`` naming the first bad key."""
    owner_dsn = env.get("AM_PG_OWNER_DSN", "").strip()
    if not owner_dsn and sys.stdin.isatty():
        owner_dsn = getpass.getpass("AM_PG_OWNER_DSN: ").strip()
    if not owner_dsn:
        raise Localized("cli.provision.no_owner")
    passwords = {}
    for role, name in PASSWORDS.items():
        value = env.get(name, "").strip()
        if not value or _PLACEHOLDER_RE.search(value):
            raise Localized("cli.provision.placeholder", name=name)
        if not _PASSWORD_RE.fullmatch(value):
            raise Localized("cli.provision.bad_password", name=name)
        passwords[role] = value
    return re.sub(r"^(postgres(?:ql)?)\+\w+://", r"\1://", owner_dsn), passwords


def provision(owner_dsn: str, passwords: dict[str, str]) -> dict:
    """Create or re-assert the roles, limits, schema and grants in the owner DSN's database."""
    done: dict[str, object] = {}
    with psycopg.connect(owner_dsn, autocommit=True) as conn:
        database = conn.info.dbname
        found = conn.execute("SELECT to_regprocedure(%s) IS NOT NULL", (LOOKUP,)).fetchone()
        if found != (True,):
            raise Localized("cli.provision.no_lookup", database=database, lookup=LOOKUP)
        for role, password in passwords.items():
            ident, verifier = sql.Identifier(role), sql.Literal(scram_sha256(password))
            exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
            verb = (
                "ALTER ROLE {} LOGIN PASSWORD {}" if exists else "CREATE ROLE {} LOGIN PASSWORD {}"
            )
            conn.execute(sql.SQL(verb).format(ident, verifier))
            done[role] = "updated" if exists else "created"
        for role, (connections, statement, lock, idle) in LIMITS.items():
            ident = sql.Identifier(role)
            conn.execute(sql.SQL("ALTER ROLE {} CONNECTION LIMIT {}").format(ident, connections))
            for setting, value in (
                ("statement_timeout", statement),
                ("lock_timeout", lock),
                ("idle_in_transaction_session_timeout", idle),
            ):
                conn.execute(
                    sql.SQL("ALTER ROLE {} SET {} = {}").format(
                        ident, sql.Identifier(setting), sql.Literal(value)
                    )
                )
        conn.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO ad_app, ad_runner, ad_migrate").format(
                sql.Identifier(database)
            )
        )
        owner = conn.execute(
            "SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (SCHEMA,)
        ).fetchone()
        if owner and owner[0] != "ad_migrate":
            raise Localized("cli.provision.wrong_owner", schema=SCHEMA, owner=owner[0])
        conn.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA} AUTHORIZATION ad_migrate")
        # The two grants of ruling B13: the gate's owner may call the membership lookup.
        conn.execute("GRANT USAGE ON SCHEMA agents_memory TO ad_migrate")
        conn.execute(f"GRANT EXECUTE ON FUNCTION {LOOKUP} TO ad_migrate")
    return {"database": database, "roles": done, "schema": SCHEMA}


def main(argv: list[str] | None = None) -> int:
    lang = reader_lang([])  # AGENTS_DEBATE_LANG, which the CLI sets from --lang, then LANG
    if argv:
        print(tr("cli.provision.usage", lang), file=sys.stderr)
        return 2
    try:
        owner_dsn, passwords = read_settings(dict(os.environ))
    except Localized as exc:
        print(tr("cli.provision.error", lang, detail=exc.text(lang)), file=sys.stderr)
        return 2
    try:
        result = provision(owner_dsn, passwords)
    except Localized as exc:
        print(tr("cli.provision.error", lang, detail=exc.text(lang)), file=sys.stderr)
        return 1
    except psycopg.Error as exc:  # the server's own words
        print(tr("cli.provision.error", lang, detail=exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0
