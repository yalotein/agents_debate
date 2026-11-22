"""Exercise the public quick_debate API through a deterministic local model."""

from types import SimpleNamespace

from agents_debate.engine import quick_debate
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

    monkeypatch.setattr("agents_debate.engine.graph.create_provider", factory)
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
    # Row 6.5: the run writes no JSON archive, even where the old setting pointed one.
    assert not (tmp_path / "archives").exists()
    state = result["state"]
    assert state["termination_status"]["reason"]
    assert {message["agent_name"] for message in state["messages"]} >= {
        "Transit planner",
        "Budget analyst",
        "Judge",
    }


def test_quick_debate_warns_when_semantic_memory_is_used(tmp_path, monkeypatch, capsys):
    """The real quick_debate graph path warns before tenant-wide recall is injected."""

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
        "agents_debate.engine.graph.create_provider", lambda *_a, **_k: FakeProvider()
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

    quick_debate(
        "A topic with memory",
        agents=[{"name": "Alice", "stance": "support"}, {"name": "Bob", "stance": "oppose"}],
        max_rounds=1,
    )

    output = " ".join(capsys.readouterr().out.split())
    assert output.count("semantic-index recall is tenant-scoped") == 1
    assert "same-tenant user isolation is required" in output
    assert "cross-user stored finding" not in output
    assert "postgresql://synthetic.invalid/db" not in output
