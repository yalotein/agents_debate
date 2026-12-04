"""Exercise the public quick_debate API through a deterministic local model."""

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
    }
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
