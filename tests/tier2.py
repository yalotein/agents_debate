"""Settings of gate tier 2 (``scripts/gate_local.sh --tier 2``) and its throwaway guard.

The gate exports these after it has started a throwaway Postgres and the agents_memory
platform. Without them a tier-2 test skips in tier 1, and a skip in tier 2 fails the gate.
"""

import os
from urllib.parse import urlsplit

import pytest

QA_DSN = os.getenv("AGENTS_MEMORY_TEST_QA_DSN", "")
OWNER_DSN = os.getenv("AGENTS_MEMORY_TEST_OWNER_DSN", "")
PLATFORM_URL = os.getenv("AD_PLATFORM_URL", "")

requires_tier2 = [
    pytest.mark.tier2,
    pytest.mark.skipif(
        not (QA_DSN and OWNER_DSN and PLATFORM_URL), reason="SKIPPED: AGENTS_MEMORY_TEST_QA_DSN"
    ),
]


def throwaway(dsn: str) -> bool:
    """A test DSN must name a loopback host and a database whose name holds qa or test."""
    parts = urlsplit(dsn)
    database = parts.path.lstrip("/")
    loopback = parts.hostname in {"127.0.0.1", "localhost", "::1"}
    return loopback and ("qa" in database or "test" in database)
