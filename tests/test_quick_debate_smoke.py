"""Exercise the public quick_debate API through a deterministic local model."""

import json
import sys
from types import SimpleNamespace

from agents_debate.orchestrator import quick_debate
from agents_debate.providers.base import AgentProvider, AgentResult


def test_quick_debate_completes_with_local_deterministic_model(tmp_path, monkeypatch):
    class FakeProvider(AgentProvider):
        def get_name(self):
            return "local-fixture"

        def is_available(self):
            return True

        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            return AgentResult(
                success=True,
                result="A deterministic local response with a supporting reason.",
                trajectory=[],
                metadata={},
            )

    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "archives"))
    monkeypatch.delenv("MODERATOR_LLM_PROVIDER", raising=False)
    monkeypatch.delenv("MINIMAX_API_KEY", raising=False)

    def factory(*_args, **_kwargs):
        return FakeProvider()

    monkeypatch.setattr("agents_debate.orchestrator.create_provider", factory)
    monkeypatch.setattr("agents_debate.agents.provider_agent.create_provider", factory)

    result = quick_debate(
        "Should cities expand public transit?",
        agents=[
            {"name": "Transit planner", "stance": "support", "role": "Planner"},
            {"name": "Budget analyst", "stance": "oppose", "role": "Analyst"},
        ],
        max_rounds=1,
    )

    assert set(result) == {
        "success",
        "status",
        "state",
        "conclusion",
        "synthesis",
        "summary",
        "export_path",
        "memory",
    }
    assert result["memory"] == "off"
    assert result["success"] is True
    assert result["status"] == "completed"
    assert isinstance(result["conclusion"], str) and result["conclusion"]
    # The fixture judge writes no footer: its text is kept but nothing is decided.
    assert result["synthesis"]["method"] == "judge_seat"
    assert result["synthesis"]["reason"] == "JUDGE_FOOTER"
    assert {
        "topic",
        "rounds",
        "total_messages",
        "stage",
        "termination_reason",
        "consensus_level",
        "consensus_measured",
        "agent_stats",
        "start_time",
        "end_time",
    } <= result["summary"].keys()
    archives = list((tmp_path / "archives").glob("*.json"))
    assert len(archives) == 1
    archive = json.loads(archives[0].read_text(encoding="utf-8"))
    assert {
        "topic",
        "description",
        "start_time",
        "end_time",
        "total_rounds",
        "total_messages",
        "final_stage",
        "shuffle_enabled",
        "status",
    } <= archive["metadata"].keys()
    assert archive["metadata"]["status"] == "completed"
    assert archive["metadata"]["topic"] == "Should cities expand public transit?"
    assert archive["shuffle_history"] == []
    assert archive["termination"]["round_vocabulary_overlap"] is None
    assert archive["termination"]["round_vocabulary_overlap_measured"] is False
    assert isinstance(archive["agents"], list) and archive["agents"]
    assert {
        "name",
        "stance",
        "role",
        "speak_count",
        "is_active",
        "last_speak_time",
    } <= archive[
        "agents"
    ][0].keys()
    assert archive["messages"]
    assert {
        "id",
        "agent",
        "stance",
        "role",
        "content",
        "timestamp",
        "round",
        "stage",
        "metadata",
        "resources",
    } <= archive["messages"][0].keys()
    assert {"content", "timestamp"} <= archive["conclusion"].keys()
    assert {
        "should_terminate",
        "reason",
        "consensus_level",
        "convergence_score",
        "round_vocabulary_overlap",
        "round_vocabulary_overlap_measured",
    } <= archive["termination"].keys()
    assert archive["metadata"]["total_messages"] == len(archive["messages"])
    assert archive["metadata"]["total_rounds"] >= 1
    assert {
        "ai_provider",
        "model",
        "agents",
        "termination",
        "shuffle_speakers",
        "enable_research",
        "timeout",
        "verbose",
        "flow_control",
    } <= archive["config"].keys()
    assert archive["config"]["termination"]["max_rounds"] == 1
    assert archive["resources"] == {"total_count": 0, "by_type": {}, "all_resources": []}
    assert {message["agent"] for message in archive["messages"]} >= {
        "Transit planner",
        "Budget analyst",
        "Judge",
    }


def test_quick_cli_warns_when_semantic_memory_is_used(tmp_path, monkeypatch, capsys):
    """The real quick CLI/graph path warns before tenant-wide recall is injected."""

    class FakeProvider(AgentProvider):
        def get_name(self):
            return "local-fixture"

        def is_available(self):
            return True

        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            assert "cross-user stored finding" in instruction
            return AgentResult(
                success=True,
                result="A deterministic local response with a supporting reason.",
                trajectory=[],
                metadata={},
            )

    class Scope:
        def __init__(self, *, tenant, user_id, namespace, thread_id):
            self.tenant = tenant
            self.user_id = user_id
            self.namespace = namespace
            self.thread_id = thread_id
            self.investigation_id = thread_id

    class FakeMemoryRepo:
        def list_investigations(self, *_args, **_kwargs):
            return []

        def start_investigation(self, scope, **_kwargs):
            return {"investigation_id": scope.thread_id}

        def search_index(self, tenant, topic, top_k=10):
            assert tenant == "agents_debate"
            assert topic == "A topic with memory"
            return {"results": [{"content": "cross-user stored finding"}]}

        def recall(self, *_args, **_kwargs):
            return SimpleNamespace(what_matters_now=[], decided=[], still_open=[], why=[])

        def record_finding(self, *_args, **_kwargs):
            return None

        def record_claim_provenance(self, *_args, **_kwargs):
            return None

    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "archives"))
    monkeypatch.setenv("AGENTS_MEMORY_DSN", "postgresql://synthetic.invalid/db")
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setattr(
        "agents_debate.orchestrator.create_provider", lambda *_a, **_k: FakeProvider()
    )
    monkeypatch.setattr(
        "agents_debate.agents.provider_agent.create_provider", lambda *_a, **_k: FakeProvider()
    )
    monkeypatch.setattr(
        "agents_debate.utils.memory.MemoryClient._create_repo", lambda *_a: FakeMemoryRepo()
    )
    monkeypatch.setattr(
        "agents_debate.utils.memory.MemoryClient._memory_api",
        staticmethod(lambda: (object, Scope)),
    )

    from agents_debate import cli

    monkeypatch.setattr(cli, "check_environment", lambda *_: True)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "agents-debate",
            "A topic with memory",
            "--rounds",
            "1",
            "--agents",
            "Alice:support",
            "Bob:oppose",
        ],
    )

    cli.quick_mode()

    output = " ".join(capsys.readouterr().out.split())
    assert output.count("semantic-index recall is tenant-scoped") == 1
    assert "same-tenant user isolation is required" in output
    assert "cross-user stored finding" not in output
    assert "postgresql://synthetic.invalid/db" not in output
