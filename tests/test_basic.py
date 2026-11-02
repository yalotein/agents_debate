"""Basic tests"""

import pytest


def test_imports():
    """Test basic imports"""
    # The imports are the assertion: each name must be importable.
    from agents_debate import DebateOrchestrator  # noqa: F401
    from agents_debate.core import DebateState, DebateConfig  # noqa: F401
    from agents_debate.agents import DebateAgent  # noqa: F401

    assert True


def test_config_creation():
    """Test configuration creation"""
    from agents_debate.core.config import AgentConfig, DebateConfig

    agent = AgentConfig(name="Test Agent", stance="support", role="Proponent")

    assert agent.name == "Test Agent"
    assert agent.stance == "support"

    config = DebateConfig(topic="Test Topic", agents=[agent])

    assert config.topic == "Test Topic"
    assert len(config.agents) == 1


def test_state_creation():
    """Test state creation"""
    from agents_debate.core.state import create_initial_state, DebateStage

    state = create_initial_state(
        topic="Test Topic",
        agents=[
            {"name": "Alice", "stance": "support", "role": "Proponent"},
            {"name": "Bob", "stance": "oppose", "role": "Opponent"},
        ],
        config={"max_rounds": 5},
    )

    assert state["topic"] == "Test Topic"
    assert state["current_stage"] == DebateStage.INIT
    assert len(state["agents"]) == 2
    assert "Alice" in state["agents"]
    assert "Bob" in state["agents"]


def test_agent_order():
    """Test agent speaking order"""
    from agents_debate.core.state import create_initial_state

    # Test speaking order: proponents first, opponents last, neutrals in middle
    state = create_initial_state(
        topic="Test Topic",
        agents=[
            {"name": "Neutral Charlie", "stance": "neutral", "role": "Neutral"},
            {"name": "Opposing Bob", "stance": "oppose", "role": "Opponent"},
            {"name": "Supporting Alice", "stance": "support", "role": "Proponent"},
        ],
        config={},
    )

    order = state["agent_order"]
    assert order[0] == "Supporting Alice"  # Proponent first
    assert order[-1] == "Opposing Bob"  # Opponent last
    assert "Neutral Charlie" in order[1:-1]  # Neutral in middle


def test_message_creation():
    """Test message creation"""
    from agents_debate.core.state import (
        create_message,
        create_initial_state,
        DebateStage,
        DebateState,  # noqa: F401 - import smoke: the name must exist
        MessageRole,
    )
    from agents_debate.core.config import (  # noqa: F401 - import smoke
        AgentConfig,
        create_default_config,
    )

    create_default_config("Test Topic", ["Alice"])
    state = create_initial_state(
        topic="Test Topic",
        agents=[{"name": "Alice", "stance": "support", "role": "Proponent"}],
        config={},
    )
    state["current_stage"] = DebateStage.OPENING
    state["current_round"] = 1

    message = create_message(
        agent_name="Alice", content="This is my statement content", state=state
    )

    assert message["agent_name"] == "Alice"
    assert message["content"] == "This is my statement content"
    assert message["stage"] == DebateStage.OPENING
    assert message["round_number"] == 1
    assert message["role"] == MessageRole.AGENT


def test_append_messages():
    """append_messages returns transcript + new messages without mutating state"""
    from agents_debate.core.state import append_messages, create_initial_state, create_message

    state = create_initial_state(
        topic="Test Topic",
        agents=[{"name": "Alice", "stance": "support", "role": "Proponent"}],
        config={},
    )
    first = create_message(agent_name="Alice", content="first", state=state)
    second = create_message(agent_name="Alice", content="second", state=state)
    state["messages"] = [first]

    result = append_messages(state, second)

    assert result == [first, second]
    assert state["messages"] == [first]  # original list untouched


def test_orchestrator_setup(monkeypatch):
    """Setup constructs the default client without needing a live provider key."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-not-a-real-provider-key")
    from agents_debate.providers.claude_code_provider import ClaudeCodeProvider

    monkeypatch.setattr(ClaudeCodeProvider, "is_available", lambda self: True)
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig

    config = DebateConfig(
        topic="Test Topic",
        agents=[
            AgentConfig(name=" ", stance="support", role="Proponent"),
            AgentConfig(name="", stance="oppose", role="Opponent"),
        ],
        termination=TerminationConfig(max_rounds=2),
    )

    orchestrator = DebateOrchestrator()
    orchestrator.setup(config)

    assert orchestrator.llm_client is not None
    assert len(orchestrator.agents) == 2
    assert set(orchestrator.agents) == {"Agent_1", "Agent_2"}
    assert orchestrator.graph is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
