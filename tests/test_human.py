"""Human participation.

This file used to be module-level print statements with no test function and
no assertion: pytest collected zero items from it while it announced "Test
passed" during collection.
"""

from agents_debate.agents.human_agent import HumanAgent
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.state import create_initial_state


def _mixed_roster():
    return [
        AgentConfig(name="Alice", stance="support", role="Proponent", is_human=True),
        AgentConfig(name="Bob", stance="oppose", role="Opponent"),
        AgentConfig(name="Charlie", stance="neutral", role="Neutral Observer"),
    ]


class TestHumanAgent:
    def test_description_marks_the_participant_as_human(self):
        human = HumanAgent(name="Alice", stance="support", role="Proponent")
        assert human.name == "Alice"
        description = human.get_description()
        assert "Proponent" in description
        assert "👤" in description, "humans are marked so the roster distinguishes them"

    def test_to_dict_marks_the_participant_human(self):
        as_dict = HumanAgent(name="Alice", stance="support", role="Proponent").to_dict()
        assert as_dict["name"] == "Alice"
        assert as_dict.get("is_human") is True


class TestHumanInState:
    def test_is_human_survives_config_to_state(self):
        roster = _mixed_roster()
        config = DebateConfig(
            topic="Test Topic", agents=roster, termination=TerminationConfig(max_rounds=1)
        )
        state = create_initial_state(
            topic=config.topic,
            agents=[a.model_dump() for a in roster],
            config=config.model_dump(),
        )

        assert set(state["agents"]) == {"Alice", "Bob", "Charlie"}
        assert state["agents"]["Alice"]["is_human"] is True
        assert state["agents"]["Bob"]["is_human"] is False
        assert state["agents"]["Charlie"]["is_human"] is False

    def test_human_participants_keep_their_stance_and_role(self):
        roster = _mixed_roster()
        state = create_initial_state(topic="t", agents=[a.model_dump() for a in roster], config={})
        alice = state["agents"]["Alice"]
        assert alice["role"] == "Proponent"
        assert alice["stance"].value == "support"


def test_an_accepted_human_statement_reaches_the_console_transcript(monkeypatch):
    """F8: row 3.6 moved the print under the AI-only branch; human speeches vanished."""
    from agents_debate.engine import speaker

    printed = []
    monkeypatch.setattr(speaker, "print_debate_message", lambda m, _s: printed.append(m))

    class TypedHuman(HumanAgent):
        def generate_response(self, state, memory_context=None):
            return "my own view", []

    roster = _mixed_roster()
    state = create_initial_state(topic="t", agents=[a.model_dump() for a in roster], config={})
    state["current_round"] = 1
    human = TypedHuman(name="Alice", stance="support", role="Proponent")
    speaker.create_agent_node(human)(state)
    assert [m["content"] for m in printed] == ["my own view"]


def test_fallback_roles_follow_the_debate_language():
    """A role that bypasses DebateConfig comes from the engine catalogue, not fixed English."""
    state = create_initial_state("话题", [{"name": "甲"}], {"language": "zh"})
    assert state["agents"]["甲"]["role"] == "辩论参与者"
    assert create_initial_state("t", [{"name": "A"}], {})["agents"]["A"]["role"] == (
        "Debate participant"
    )
    assert HumanAgent(name="甲", stance="support", language="zh").role == "辩论参与者"
    assert HumanAgent(name="甲", language="zh").persona == "辩论参与者"
