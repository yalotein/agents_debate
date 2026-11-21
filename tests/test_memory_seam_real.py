"""The debate-to-memory seam against a real agents_memory database (plan row 1.8).

Runs only when AGENTS_MEMORY_TEST_QA_DSN names a throwaway agents_memory QA database
(role am_app, migrations applied, row-level security on). No mocks: the exact calls
the debate makes. Each run writes under a fresh personal scope and leaves its rows.
"""

import os
import uuid

import pytest

from agents_debate.utils.memory import MemoryClient

QA_DSN = os.getenv("AGENTS_MEMORY_TEST_QA_DSN")
pytestmark = pytest.mark.skipif(not QA_DSN, reason="SKIPPED: AGENTS_MEMORY_TEST_QA_DSN")


def test_personal_scope_writes_and_recalls_one_finding():
    tenant = f"ad_seam_{uuid.uuid4().hex[:12]}"
    client = MemoryClient(dsn=QA_DSN, tenant=tenant)
    try:
        assert client.enabled, "tenant equal to user must be accepted"
        assert client.start_investigation("seam check")
        assert client.record_finding("Seam finding survives", "Bot_1", stance="support")
        assert client.close_investigation("No-synthesis template", decided=False)

        recalled = client.recall_investigation()
        assert "Seam finding survives" in str(recalled["findings"])
        assert "No-synthesis template" in str(recalled["findings"])
        assert "No-synthesis template" not in str(recalled["decided"])
        assert client.status == "ok"
    finally:
        client.close()


def test_old_default_pair_is_refused_and_says_why(capsys):
    client = MemoryClient(dsn=QA_DSN, tenant="agents_debate", user="debate_system")

    assert client.enabled is False
    assert "scope refused" in " ".join(capsys.readouterr().out.split())
