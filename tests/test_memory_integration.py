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
import tomllib
from pathlib import Path
from unittest import mock

import pytest

from agents_debate.core.config import MemoryConfig
from agents_debate.utils.memory import MemoryClient, create_memory_client


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Isolate tests from the developer's environment."""
    monkeypatch.delenv("AGENTS_MEMORY_DSN", raising=False)
    monkeypatch.delenv("AGENTS_MEMORY_API_KEY", raising=False)


class TestFactory:
    def test_memory_config_default_is_automatic(self):
        assert MemoryConfig().enabled is None

    def test_returns_none_without_dsn(self):
        assert create_memory_client({}) is None

    def test_pydantic_default_dict_without_env_is_off(self):
        """model_dump() emits enabled=False — with no env DSN, stays off."""
        config = {"memory": {"enabled": False, "dsn": None}}
        assert create_memory_client(config) is None

    def test_explicit_enable_without_dsn_warns_and_stays_disabled(self, capsys):
        config = {"memory": {"enabled": True, "dsn": None}}

        assert create_memory_client(config) is None
        output = " ".join(capsys.readouterr().out.split())
        assert output.count("Shared memory was enabled but no DSN is configured") == 1

    def test_env_dsn_overrides_pydantic_default(self):
        """The GUI/CLI path: model_dump() has enabled=None and env DSN set."""
        config = {"memory": {"enabled": None, "dsn": None}}
        with mock.patch.object(MemoryClient, "__init__", return_value=None) as init:
            with mock.patch.dict(os.environ, {"AGENTS_MEMORY_DSN": "postgresql://env"}):
                create_memory_client(config)
                assert init.call_args.kwargs["dsn"] == "postgresql://env"

    def test_explicit_false_disables_even_when_env_dsn_is_present(self):
        config = {"memory": {"enabled": False, "dsn": None}}
        with mock.patch.object(MemoryClient, "__init__") as init:
            with mock.patch.dict(os.environ, {"AGENTS_MEMORY_DSN": "postgresql://env"}):
                assert create_memory_client(config) is None
        init.assert_not_called()

    def test_env_dsn_auto_enables(self):
        config = {"memory": {"enabled": True, "dsn": "postgresql://u:p@127.0.0.1:5432/db"}}
        with mock.patch.object(MemoryClient, "__init__", return_value=None) as init:
            create_memory_client(config)
            init.assert_called_once_with(
                dsn="postgresql://u:p@127.0.0.1:5432/db",
                api_key=None,
                tenant="agents_debate",
                user="debate_system",
                semantic_index_enabled=True,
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
        assert self._client().record_citation("c", "a", "src", "url", {"k": "v"}) is False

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

    def test_missing_package_disables_client_with_one_actionable_warning(self, capsys):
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
        output = " ".join(capsys.readouterr().out.split())
        assert output.count("AGENTS_MEMORY_DSN is set") == 1
        assert "memory is DISABLED" in output
        assert "Install the sibling package alongside agents_debate" in output

    def test_repo_initialization_error_disables_client_without_leaking_exception(self, capsys):
        secret_canary = "synthetic-dsn-error-detail-must-not-be-logged"
        with mock.patch.object(
            MemoryClient,
            "_create_repo",
            side_effect=ValueError(f"malformed DSN {secret_canary}"),
        ):
            client = create_memory_client(
                {"memory": {"enabled": True, "dsn": "postgresql://invalid"}}
            )

        assert client.enabled is False
        output = " ".join(capsys.readouterr().out.split())
        assert output.count("Failed to initialize agents_memory") == 1
        assert secret_canary not in output

    def test_guide_documents_invalid_dsn_as_nonfatal(self):
        guide = (
            Path(__file__).resolve().parents[1] / "docs/agents_memory_integration.md"
        ).read_text(encoding="utf-8")

        assert "| Invalid DSN or adapter initialization error | Warning at startup" in guide

    def test_guide_documents_auto_default_opt_out_and_no_dsn_warning(self):
        guide = (
            Path(__file__).resolve().parents[1] / "docs/agents_memory_integration.md"
        ).read_text(encoding="utf-8")

        assert "`memory.enabled` is unset (`None`)" in guide
        assert "An explicit `memory.enabled=False` opts out" in guide
        assert "| `enabled` | `None` |" in guide
        assert "Explicitly enabled, but no DSN configured" in guide


class TestRepositoryProbeContract:
    def test_memory_extra_matches_agents_memory_psycopg3_driver(self):
        project = tomllib.loads(
            (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
        )
        dependencies = project["project"]["optional-dependencies"]["memory"]

        assert "psycopg[binary]>=3" in dependencies
        assert not any(item.lower().startswith("psycopg2") for item in dependencies)

    @pytest.mark.parametrize(
        ("dsn", "expected"),
        [
            (
                "postgresql://user:pass@db.example.test:5432/memory?sslmode=require",
                "postgresql+psycopg://user:pass@db.example.test:5432/memory?sslmode=require",
            ),
            (
                "postgres://user:pass@db.example.test/memory",
                "postgresql+psycopg://user:pass@db.example.test/memory",
            ),
            (
                "postgresql+psycopg://user:pass@db.example.test/memory",
                "postgresql+psycopg://user:pass@db.example.test/memory",
            ),
            (
                "postgresql+psycopg2://user:pass@db.example.test/memory",
                "postgresql+psycopg2://user:pass@db.example.test/memory",
            ),
        ],
    )
    def test_create_repo_selects_explicit_psycopg3_driver_for_plain_dsn(self, dsn, expected):
        observed = {}
        sentinel = object()

        class Repo:
            @classmethod
            def from_url(cls, url):
                observed["url"] = url
                return sentinel

        with mock.patch.object(MemoryClient, "_memory_api", return_value=(Repo, object)):
            assert MemoryClient._create_repo(dsn) is sentinel

        assert observed["url"] == expected

    def test_memory_api_key_is_not_used_on_direct_dsn_path(self, monkeypatch):
        monkeypatch.setenv("AGENTS_MEMORY_API_KEY", "synthetic-memory-key")

        class Scope:
            def __init__(self, **values):
                self.__dict__.update(values)

        class Repo:
            def list_investigations(self, _scope):
                return []

        with mock.patch.object(MemoryClient, "_create_repo", return_value=Repo()) as create_repo:
            with mock.patch.object(MemoryClient, "_memory_api", return_value=(object, Scope)):
                client = MemoryClient(dsn="postgresql://isolated-test")

        assert client.enabled is True
        assert client.api_key == "synthetic-memory-key"  # reserved for a future HTTP/MCP path
        create_repo.assert_called_once_with("postgresql://isolated-test")

    def test_reachability_probe_uses_public_scope_argument(self):
        class Scope:
            def __init__(self, **values):
                self.__dict__.update(values)

        class Repo:
            def __init__(self):
                self.probe_scope = None

            def list_investigations(self, scope):
                self.probe_scope = scope
                return []

        repo = Repo()
        with mock.patch.object(MemoryClient, "_create_repo", return_value=repo):
            with mock.patch.object(MemoryClient, "_memory_api", return_value=(object, Scope)):
                client = MemoryClient(dsn="postgresql://isolated-test")

        assert client.enabled is True
        assert repo.probe_scope.tenant == "agents_debate"
        assert repo.probe_scope.user_id == "debate_system"
        assert repo.probe_scope.namespace == "investigation"
        assert repo.probe_scope.thread_id

    def test_write_failure_disables_memory_and_is_not_retried(self):
        class Repo:
            calls = 0

            def record_finding(self, *_args, **_kwargs):
                self.calls += 1
                raise RuntimeError("simulated database write failure")

        client = MemoryClient(dsn=None)
        repo = Repo()
        client.enabled = True
        client._repo = repo
        with mock.patch.object(client, "_require_scope", return_value=object()):
            assert client.record_finding("claim", "agent") is False
            assert client.enabled is False
            assert client.record_finding("claim", "agent") is False

        assert repo.calls == 1

    def test_verified_conclusion_maps_to_agents_memory_decided_status(self):
        class Repo:
            status = None

            def record_finding(self, *_args, **kwargs):
                self.status = kwargs["status"]

        client = MemoryClient(dsn=None)
        repo = Repo()
        client.enabled = True
        client._repo = repo
        with mock.patch.object(client, "_require_scope", return_value=object()):
            assert client.record_finding("Judge conclusion", "Moderator", status="verified")

        assert repo.status == "decided"
