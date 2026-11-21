"""No early stop (decision B16): only the last round, a stop or muted seats end a debate.

The word-overlap stop was deleted in rescue row 3.6. The overlap is still
measured and reported, and it never routes a debate to the judge.
"""

import pytest
from pydantic import ValidationError

from agents_debate.core.config import TerminationConfig
from agents_debate.core.state import create_initial_state, create_message
from agents_debate.engine.moderator import ModeratorNode
from agents_debate.engine.termination import round_overlap


def repeated_rounds_state(current_round: int, max_rounds: int = 5):
    state = create_initial_state(
        topic="test topic",
        agents=[
            {"name": "A", "stance": "support", "role": "participant"},
            {"name": "B", "stance": "oppose", "role": "participant"},
        ],
        config={"termination": {"max_rounds": max_rounds}},
    )
    state["current_stage"] = ModeratorNode.stage_for_round(current_round, max_rounds)
    for round_number in range(1, current_round + 1):
        state["current_round"] = round_number
        for name in ("A", "B"):
            state["messages"].append(
                create_message(agent_name=name, content="alpha beta gamma", state=state)
            )
    state["current_speaker"] = "B"
    return state


def test_identical_rounds_do_not_end_the_debate_before_the_last_round():
    state = repeated_rounds_state(current_round=3)
    assert round_overlap(state, 3) == 1.0

    command = ModeratorNode()(state)

    assert command.goto != "judge_node"
    assert command.update["current_round"] == 4


def test_the_last_complete_round_ends_with_the_measured_overlap():
    state = repeated_rounds_state(current_round=5)

    command = ModeratorNode()(state)

    assert command.goto == "judge_node"
    status = command.update["termination_status"]
    assert status["code"] == "max_rounds"
    assert status["consensus_level"] == 1.0


@pytest.mark.parametrize(
    "field",
    ["consensus_threshold", "convergence_threshold", "idle_rounds", "enable_early_termination"],
)
def test_the_deleted_early_stop_settings_are_refused(field):
    with pytest.raises(ValidationError):
        TerminationConfig(**{field: 1})
