"""Shared fixtures for hermetic tests."""

import pytest


@pytest.fixture(autouse=True)
def fresh_readiness_cache():
    """Readiness is cached per CLI kind for the process; each test probes afresh."""
    from agents_debate.providers.process import READY_KINDS

    READY_KINDS.clear()
    yield
    READY_KINDS.clear()
