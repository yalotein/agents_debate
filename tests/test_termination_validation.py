"""Moderator early stop: the measured heuristic only (no model call, row 3.2)."""

from agents_debate.core.state import create_initial_state, create_message
from agents_debate.nodes.moderator_node import ModeratorNode


def make_state(*, complete_round=True):
    state = create_initial_state(
        topic="test topic",
        agents=[
            {"name": "A", "stance": "support", "role": "participant"},
            {"name": "B", "stance": "oppose", "role": "participant"},
        ],
        config={"termination": {"max_rounds": 5}},
    )
    state["current_round"] = 3
    names = ("A", "B", "A", "B") if complete_round else ("A",)
    for name in names:
        state["messages"].append(
            create_message(agent_name=name, content=f"round three by {name}", state=state)
        )
    return state


def test_heuristic_consensus_uses_single_round_overlap_threshold():
    state = make_state(complete_round=False)
    state["config"]["termination"].update(
        {"consensus_threshold": 0.9, "convergence_threshold": 1.0, "idle_rounds": 2}
    )
    state["messages"].clear()
    for round_number, phrase in ((2, "alpha beta gamma"), (3, "alpha beta gamma")):
        state["current_round"] = round_number
        for name in ("A", "B"):
            state["messages"].append(create_message(agent_name=name, content=phrase, state=state))
    state["current_round"] = 3

    result = ModeratorNode()._heuristic_termination_check(state)

    assert result["should_terminate"] is True
    assert result["consensus_level"] == 1.0
    assert result["reason"] == "Reached consensus threshold (90%)"


def test_early_stop_is_not_consulted_until_every_speaker_finishes_round():
    state = make_state(complete_round=False)
    moderator = ModeratorNode()

    result = moderator._check_termination(state)

    assert result["should_terminate"] is False
    assert result["reason"] == "Current round is incomplete; continue to remaining speakers"

    state["messages"].append(
        create_message(agent_name="B", content="round three by B", state=state)
    )
    result = moderator._check_termination(state)

    assert result["reason"] != "Current round is incomplete; continue to remaining speakers"
    assert result == moderator._heuristic_termination_check(state)
