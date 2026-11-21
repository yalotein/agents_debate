"""What the tenant store's migrations and one-shots promise without a database (tier 1).

Design 12 section 3.1: no policy or code reads a session setting. Ruling E2: never FORCE
row-level security, never BYPASSRLS. Ruling B9: each migration has a rollback twin. Design 50:
provision reads the owner DSN and the three passwords from its own environment and refuses a
placeholder, and both one-shots run before the debate parser and before any .env is read.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from agents_debate import migrate
from agents_debate.i18n import Localized
from agents_debate.provision import read_settings

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "agents_debate" / "migrations"
GOOD = {
    "AM_PG_OWNER_DSN": "postgresql://owner:pw@127.0.0.1:1/agents_memory_qa",
    "AD_APP_PASSWORD": "a" * 64,
    "AD_RUNNER_PASSWORD": "b" * 64,
    "AD_MIGRATE_PASSWORD": "c" * 64,
}


def test_the_package_ships_the_migrations_in_order():
    assert list(migrate.discover())[0] == "0001_tenant.sql"


def test_no_migration_reads_a_session_setting_forces_rls_or_bypasses_it():
    for path in sorted(MIGRATIONS.rglob("*.sql")):
        code = re.sub(r"--[^\n]*", "", path.read_text())  # comments may name what is banned
        assert "current_setting" not in code, path.name
        assert not re.search(r"FORCE\s+ROW\s+LEVEL", code, re.IGNORECASE), path.name
        assert "BYPASSRLS" not in code.upper(), path.name


def test_every_migration_has_a_rollback_twin():
    for path in MIGRATIONS.glob("*.sql"):
        assert (MIGRATIONS / "rollback" / f"{path.stem}.down.sql").is_file(), path.name


def test_provision_reads_its_settings_and_strips_a_driver_suffix():
    env = dict(GOOD, AM_PG_OWNER_DSN="postgresql+psycopg://owner:pw@127.0.0.1:1/qa")
    dsn, passwords = read_settings(env)
    assert dsn == "postgresql://owner:pw@127.0.0.1:1/qa"
    assert passwords == {"ad_app": "a" * 64, "ad_runner": "b" * 64, "ad_migrate": "c" * 64}


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("AD_APP_PASSWORD", ""),
        ("AD_RUNNER_PASSWORD", "CHANGEME-run-gen_secrets"),
        ("AD_MIGRATE_PASSWORD", "short"),
        ("AD_APP_PASSWORD", "has a space in it, long enough"),
        ("AD_APP_PASSWORD", "S3cret@prod/db#2026xx"),  # would break the DSN secrets.sh builds
    ],
)
def test_provision_refuses_a_missing_short_or_placeholder_password(name, value):
    with pytest.raises(Localized, match=name):
        read_settings(dict(GOOD, **{name: value}))


def test_provision_needs_the_owner_dsn():
    env = {k: v for k, v in GOOD.items() if k != "AM_PG_OWNER_DSN"}
    with pytest.raises(Localized, match="AM_PG_OWNER_DSN"):
        read_settings(env)  # pytest's stdin is not a terminal, so nothing is prompted


@pytest.mark.parametrize(
    ("lang", "command", "message"),
    [
        ("en", "migrate", "AD_MIGRATE_DSN is not set"),
        ("en", "provision", "AM_PG_OWNER_DSN is not set"),
        ("zh", "migrate", "未设置 AD_MIGRATE_DSN"),
        ("zh", "provision", "未设置 AM_PG_OWNER_DSN"),
    ],
)
def test_the_one_shots_run_before_the_debate_parser(tmp_path, lang, command, message):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AD_", "AM_PG_"))}
    env["AGENTS_DEBATE_LANG"] = lang
    # A .env in the working directory must not supply the missing setting.
    (tmp_path / ".env").write_text("AD_MIGRATE_DSN=postgresql://x:y@127.0.0.1:1/qa\n")
    done = subprocess.run(
        [sys.executable, "-m", "agents_debate", command],
        cwd=tmp_path,
        env=dict(env, PYTHONPATH=str(ROOT)),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 2
    assert message in done.stderr
