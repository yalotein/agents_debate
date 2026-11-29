"""Shared fixtures for hermetic tests."""

import pytest

from agents_debate.runner.canary import codex_read_canary as REAL_CODEX_CANARY

# The report scrubber's hooks (tests/report_redaction.py): pytest finds a hook by its name in
# this module, and this is the one conftest every test under tests/ has in common (I-098).
from tests.report_redaction import (  # noqa: F401
    pytest_collection_modifyitems,
    pytest_make_collect_report,
    pytest_runtest_makereport,
    pytest_warning_recorded,
)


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
    runner does. No test calls a real debater for it: Claude's canary answers REFUSED for the
    process and Codex's cannot conclude (ruling F35: the kind stays off), unless the test asks
    for ``live_read_canary``, and the verdicts a process keeps do not outlive a test."""
    from agents_debate.runner import canary

    monkeypatch.setattr(canary, "VERDICTS", {})
    monkeypatch.setattr(canary, "CODEX_VERDICTS", {})
    if "live_read_canary" in request.fixturenames:
        return
    monkeypatch.setattr(
        canary,
        "codex_read_canary",
        lambda codex_path="codex": (
            canary.INCONCLUSIVE,
            ["INCONCLUSIVE: a test's stand-in; no Codex CLI was asked"],
        ),
    )
    monkeypatch.setattr(
        canary,
        "claude_read_canary",
        lambda claude_path="claude": (
            canary.REFUSED,
            ["REFUSED: a test's stand-in; no debater was asked"],
        ),
    )


@pytest.fixture
def live_codex_canary(read_canary_stand_in, monkeypatch):
    """A test that asks for it runs the real Codex read canary, on a stand-in ``codex`` of its own;
    Claude's stays stood in, so a test that also reaches the engine or the runner asks no claude."""
    from agents_debate.runner import canary

    monkeypatch.setattr(canary, "codex_read_canary", REAL_CODEX_CANARY)
