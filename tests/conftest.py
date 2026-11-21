"""Shared fixtures for hermetic tests."""

import pytest


@pytest.fixture(autouse=True)
def isolate_debate_outputs(tmp_path, monkeypatch):
    """Keep default archive writes inside the per-test temporary directory."""
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "debate-outputs"))


@pytest.fixture(autouse=True)
def feishu_debate_group(monkeypatch):
    """The Feishu door refuses every chat until a group is configured."""
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")


@pytest.fixture(autouse=True)
def fresh_global_message_gateway():
    """A stop or interrupt one test leaves on the process-wide gateway must not
    abort the next test's speech (ProviderAgent checks it before calling the CLI)."""
    from agents_debate.core.message_gateway import reset_message_gateway

    reset_message_gateway()
    yield
    reset_message_gateway()


@pytest.fixture(autouse=True)
def fresh_readiness_cache():
    """Readiness is cached per CLI kind for the process; each test probes afresh."""
    from agents_debate.providers.process import READY_KINDS

    READY_KINDS.clear()
    yield
    READY_KINDS.clear()
