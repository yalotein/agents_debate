"""Shared fixtures for hermetic tests."""

import pytest


@pytest.fixture(autouse=True)
def fresh_readiness_cache():
    """Readiness is cached per CLI kind for the process; each test probes afresh."""
    from agents_debate.providers.process import READY_KINDS

    READY_KINDS.clear()
    yield
    READY_KINDS.clear()


@pytest.fixture
def live_read_canary():
    """A test that asks for it runs the real read canary, on a stand-in CLI or provider of its own."""


@pytest.fixture(autouse=True)
def read_canary_stand_in(request, monkeypatch):
    """The in-process engine asks the read canary before a Claude Code seat starts (E13), as the
    runner does. No test calls a real debater for it: the canary answers REFUSED for the process
    unless the test asks for ``live_read_canary``, and the verdicts a process keeps do not outlive
    a test."""
    from agents_debate.runner import canary

    monkeypatch.setattr(canary, "VERDICTS", {})
    if "live_read_canary" in request.fixturenames:
        return
    monkeypatch.setattr(
        canary,
        "claude_read_canary",
        lambda claude_path="claude": (
            canary.REFUSED,
            ["REFUSED: a test's stand-in; no debater was asked"],
        ),
    )
