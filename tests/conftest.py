"""Shared fixtures for hermetic tests."""

import pytest


@pytest.fixture(autouse=True)
def isolate_debate_outputs(tmp_path, monkeypatch):
    """Keep default archive writes inside the per-test temporary directory."""
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "debate-outputs"))
