"""Integration tests for the agents_memory integration.

These tests exercise the MemoryClient wrapper WITHOUT requiring the real
agents_memory package or a live database:

- Degradation paths (no DSN / unreachable DSN / missing package) must never
  raise — memory is an optional feature and a debate must run without it.
- Factory enablement logic (explicit flag vs env-var auto-enable).

Live-database verification (writes + recall against the real agents_memory
schema) is covered by scripts under examples/ and the runbook in
docs/agents_memory_integration.md; it is intentionally not part of the unit
suite so `pytest tests/` stays hermetic.
"""

import os
from unittest import mock

import pytest

from agents_debate.utils.memory import MemoryClient, create_memory_client


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Isolate tests from the developer's environment."""
    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("AGENTS_MEMORY_API_KEY", raising=False)


class TestFactory:
    def test_returns_none_without_dsn(self):
        assert create_memory_client({}) is None

    def test_pydantic_default_dict_without_env_is_off(self):
        """model_dump() emits enabled=False — with no env DSN, stays off."""
        config = {"memory": {"enabled": False, "dsn": None}}
        assert create_memory_client(config) is None

    def test_env_dsn_overrides_pydantic_default(self):
        """The GUI/CLI path: model_dump() has enabled=False but env DSN set."""
        config = {"memory": {"enabled": False, "dsn": None}}
        with mock.patch.object(MemoryClient, "__init__", return_value=None) as init:
            with mock.patch.dict(os.environ, {"AGENTS_MEMORY_DSN": "postgresql://env"}):
                create_memory_client(config)
                assert init.call_args.kwargs["dsn"] == "postgresql://env"

    def test_env_dsn_auto_enables(self):
        config = {"memory": {"enabled": True, "dsn": "postgresql://u:p@127.0.0.1:5432/db"}}
        with mock.patch.object(MemoryClient, "__init__", return_value=None) as init:
            create_memory_client(config)
            init.assert_called_once_with(
                dsn="postgresql://u:p@127.0.0.1:5432/db",
                api_key=None,
                tenant="agents_debate",
                user="debate_system",
            )

    def test_config_dsn_wins_over_env(self, monkeypatch):
        monkeypatch.setenv("AGENTS_MEMORY_DSN", "postgresql://env-dsn")
        config = {"memory": {"enabled": True, "dsn": "postgresql://config-dsn"}}
        with mock.patch.object(MemoryClient, "__init__", return_value=None) as init:
            create_memory_client(config)
            assert init.call_args.kwargs["dsn"] == "postgresql://config-dsn"


class TestDisabledClient:
    """A client that never connected must be a silent no-op, never raise."""

    def _client(self) -> MemoryClient:
        client = MemoryClient(dsn=None)
        assert client.enabled is False
        return client

    def test_start_investigation_noop(self):
        assert self._client().start_investigation("topic") is None

    def test_record_finding_noop(self):
        assert self._client().record_finding(claim="c", agent_name="a") is False

    def test_record_provenance_noop(self):
        assert self._client().record_claim_provenance(claim="c", source="s") is False

    def test_record_citation_noop(self):
        assert (
            self._client()
            .record_citation("c", "a", "src", "url", {"k": "v"})
            is False
        )

    def test_recall_noop(self):
        assert self._client().recall_investigation() == {}

    def test_memory_summary_empty(self):
        assert self._client().get_debate_memory_summary() == ""

    def test_relevant_claims_empty(self):
        assert self._client().get_relevant_claims("topic") == []

    def test_close_is_idempotent(self):
        client = self._client()
        client.close()
        client.close()


class TestUnreachableDatabase:
    def test_unreachable_dsn_disables_client(self):
        """Bad DSN: constructor must not raise, `enabled` must be False."""
        client = MemoryClient(dsn="postgresql://nobody:nope@127.0.0.1:1/void")
        assert client.enabled is False
        assert client.start_investigation("t") is None
        assert client.record_finding(claim="c", agent_name="a") is False

    def test_missing_package_disables_client(self):
        """DSN present but agents_memory not importable: clean disable."""
        # Simulate the package being absent by breaking its import.
        import builtins

        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name.startswith("extensions.memory") or name.startswith("agents_memory"):
                raise ImportError(f"simulated: {name}")
            return real_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=fake_import):
            client = MemoryClient(dsn="postgresql://u:p@127.0.0.1:5432/db")
        assert client.enabled is False
