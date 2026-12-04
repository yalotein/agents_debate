import pytest
from pydantic import ValidationError

from agents_debate.core.config import AgentConfig, DebateConfig, WorkspaceConfig


def test_debate_config_generates_names_for_blank_agent_names():
    config = DebateConfig(
        topic="  topic  ",
        agents=[AgentConfig(), AgentConfig(name=" ")],
    )

    assert config.topic == "topic"
    assert [agent.name for agent in config.agents] == ["Agent_1", "Agent_2"]


@pytest.mark.parametrize("topic", ["", "   ", "\n\t"])
def test_debate_config_rejects_empty_topic(topic):
    with pytest.raises(ValidationError, match="topic must not be empty"):
        DebateConfig(topic=topic)


@pytest.mark.parametrize(
    "names",
    [
        ["Alice", "Alice"],
        ["Alice", " alice "],
        ["Agent_2", ""],
    ],
)
def test_debate_config_rejects_ambiguous_agent_names(names):
    with pytest.raises(ValidationError, match="agent names must be unique"):
        DebateConfig(topic="topic", agents=[AgentConfig(name=name) for name in names])


def test_debate_config_bounds_agent_count():
    """Eight debaters run, the design's count (design 10 section 6); a ninth is refused (I-061)."""
    DebateConfig(topic="topic", agents=[AgentConfig(name=f"Agent {i}") for i in range(8)])
    with pytest.raises(ValidationError, match="at most 8 participants"):
        DebateConfig(topic="topic", agents=[AgentConfig(name=f"Agent {i}") for i in range(9)])


def test_debate_config_bounds_topic_and_agent_prompts():
    with pytest.raises(ValidationError):
        DebateConfig(topic="x" * 2_001)
    with pytest.raises(ValidationError):
        AgentConfig(system_prompt="x" * 12_001)
    with pytest.raises(ValidationError):
        DebateConfig(topic="topic", timeout=601)


def test_workspace_config_bounds_collection_and_item_sizes():
    with pytest.raises(ValidationError):
        WorkspaceConfig(background_docs=["doc"] * 21)
    with pytest.raises(ValidationError):
        WorkspaceConfig(background_docs=["x" * 40_001])
    with pytest.raises(ValidationError):
        WorkspaceConfig(reference_links=["https://example.com/" + "x" * 2_048])


def test_a_terminal_human_seat_is_refused():
    """Row 5.6: the terminal HumanAgent is gone; a person takes a `human` seat through the runner."""
    with pytest.raises(ValidationError):
        AgentConfig(name="Me", is_human=True)
