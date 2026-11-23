"""Fixtures of the Feishu bridge's tests (``tests/bridges/``)."""

import pytest

from agents_debate.bridges import feishu

from tests.bridges.fake_feishu import FakeFeishu


@pytest.fixture
def fake(monkeypatch):
    """A local fake Feishu whose retries do not wait, closed when the test is over."""
    monkeypatch.setattr(feishu, "BACKOFF_S", 0.0)
    server = FakeFeishu()
    yield server
    server.close()
