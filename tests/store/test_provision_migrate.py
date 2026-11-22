"""``agents-debate provision`` and ``migrate`` on the gate's throwaway database (tier 2).

The gate has already run both once. A second run of each must change nothing it should
keep, and migrate must refuse a role that does not own the schema.
"""

import os

import pytest

from agents_debate.i18n import Localized
from agents_debate.migrate import apply_migrations
from agents_debate.provision import provision, read_settings
from tests.store.support import connect
from tests.tier2 import OWNER_DSN, requires_tier2

pytestmark = requires_tier2


def test_provision_runs_again_and_keeps_every_role_working():
    owner_dsn, passwords = read_settings(dict(os.environ, AM_PG_OWNER_DSN=OWNER_DSN))
    result = provision(owner_dsn, passwords)
    assert result["roles"] == {"ad_app": "updated", "ad_runner": "updated", "ad_migrate": "updated"}
    for name in ("AD_DSN", "AD_RUNNER_DSN", "AD_MIGRATE_DSN"):
        with connect(name) as conn:
            assert conn.execute("SELECT 1").fetchone() == (1,)


def test_migrate_again_applies_nothing():
    assert apply_migrations(os.environ["AD_MIGRATE_DSN"]) == []
    with connect("AD_MIGRATE_DSN") as conn:
        applied = conn.execute("SELECT filename FROM agents_debate.schema_migrations").fetchall()
    assert {("0001_tenant.sql",), ("0002_run.sql",), ("0003_ledger.sql",)} <= set(applied)


def test_migrate_refuses_a_role_that_does_not_own_the_schema():
    with pytest.raises(Localized, match="not owned by this role"):
        apply_migrations(os.environ["AD_DSN"])
