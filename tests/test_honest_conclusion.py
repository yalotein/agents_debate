"""Honest conclusions and consensus labels (plan M5.3).

The 2026-10-04 review found the judge's fallback conclusion was a fixed
template ("there are still differences on core issues... Further discussion
or compromise solutions are recommended") that no analysis produced, and the
consensus header printed a percentage even when nothing was measured (the
fallback even printed a fabricated 30%).

These tests pin:

- the fallback conclusion is derived from state: per-agent stance, speech
  count, one-line last position, rounds, termination reason, consensus line;
- a level is printed only when the round-vocabulary overlap was actually
  measurable; otherwise the label says "no measured consensus".
"""

from agents_debate.core.state import create_initial_state, create_message
from agents_debate.nodes.judge_node import JudgeNode, build_fallback_conclusion, measured_consensus
from agents_debate.utils.display import print_conclusion

OLD_TEMPLATE_FRAGMENT = "Further discussion or compromise solutions are recommended"


def make_state(rounds: int = 3, stop_after_round: int = 2) -> dict:
    """A small crafted debate state: 2 agents, one message per round."""
    state = create_initial_state(
        topic="chocolate vs vanilla ice cream",
        agents=[
            {"name": "Pro", "stance": "support", "role": "chocolate advocate"},
            {"name": "Con", "stance": "oppose", "role": "vanilla advocate"},
        ],
        config={},
    )
    speeches = {
        "Pro": [
            "Chocolate wins on flavor depth and melt texture.",
            "Chocolate still wins; cocoa content is the deciding factor.",
        ],
        "Con": [
            "Vanilla is far more versatile in baking.",
            "Vanilla remains more versatile, and pairs with everything.",
        ],
    }
    for round_number in range(1, stop_after_round + 1):
        state["current_round"] = round_number
        for name in ("Pro", "Con"):
            if name == "Con" and round_number > 1:
                continue  # Con speaks once, so speech counts differ per agent
            state["messages"].append(
                create_message(
                    agent_name=name, content=speeches[name][round_number - 1], state=state
                )
            )
            state["agents"][name]["speaks_count"] += 1
    state["current_round"] = rounds if rounds >= stop_after_round else stop_after_round
    state["termination_status"] = {
        "should_terminate": True,
        "reason": "Reached maximum rounds 3",
        "consensus_level": 0.0,
        "convergence_score": 0.0,
    }
    return state


class TestFallbackConclusion:
    def test_derived_from_state_not_template(self):
        state = make_state()
        conclusion = build_fallback_conclusion(state, consensus=None)

        # Per-agent data: stance + speaks_count + one-line last position
        assert "Pro" in conclusion
        assert "support" in conclusion
        assert "2 speeches" in conclusion
        assert "Chocolate still wins; cocoa content is the deciding factor." in conclusion
        assert "Con" in conclusion
        assert "oppose" in conclusion
        assert "1 speech" in conclusion
        assert "Vanilla is far more versatile in baking." in conclusion
        # Rounds + termination reason + topic
        assert "3 round" in conclusion
        assert "Reached maximum rounds 3" in conclusion
        assert "chocolate vs vanilla ice cream" in conclusion
        # The old hard-coded recommendation sentence must be gone
        assert OLD_TEMPLATE_FRAGMENT not in conclusion

    def test_labels_itself_as_heuristic(self):
        conclusion = build_fallback_conclusion(make_state(), consensus=None)
        assert "euristic" in conclusion  # "[Heuristic summary ...]" marker

    def test_measured_consensus_line(self):
        conclusion = build_fallback_conclusion(make_state(), consensus=0.5)
        assert "Consensus (round vocabulary overlap): 50%" in conclusion
        assert "no measured consensus" not in conclusion

    def test_unmeasured_consensus_line(self):
        conclusion = build_fallback_conclusion(make_state(), consensus=None)
        assert "no measured consensus" in conclusion

    def test_silent_agent_gets_explicit_marker(self):
        state = make_state()
        state["agents"]["Quiet"] = dict(state["agents"]["Pro"])
        state["agents"]["Quiet"]["name"] = "Quiet"
        state["agents"]["Quiet"]["speaks_count"] = 0
        conclusion = build_fallback_conclusion(state, consensus=None)
        assert "Quiet" in conclusion
        assert "no statement recorded" in conclusion

    def test_multiline_speech_collapses_to_first_line(self):
        state = make_state()
        state["current_round"] = 1
        state["messages"].append(
            create_message(
                agent_name="Pro",
                content="First line is the position.\nSecond line is detail.",
                state=state,
            )
        )
        conclusion = build_fallback_conclusion(state, consensus=None)
        assert "First line is the position." in conclusion
        assert "Second line is detail." not in conclusion


class TestMeasuredConsensus:
    def test_none_before_two_rounds(self):
        state = make_state(stop_after_round=1)
        state["current_round"] = 1
        assert measured_consensus(state) is None

    def test_overlap_measured_with_two_rounds(self):
        state = make_state(stop_after_round=2)
        state["current_round"] = 2
        overlap = measured_consensus(state)
        assert overlap is not None
        assert 0.0 <= overlap <= 1.0
        # Round 2 speeches deliberately share words with round 1
        assert overlap > 0.0

    def test_none_when_last_round_has_no_vocabulary(self):
        state = make_state(stop_after_round=2)
        state["current_round"] = 3  # round 3 exists but nobody spoke in it
        assert measured_consensus(state) is None


class TestPrintConclusion:
    def test_unmeasured_shows_no_measured_consensus(self, capsys):
        print_conclusion("Some conclusion text.", None)
        out = capsys.readouterr().out
        assert "no measured consensus" in out
        assert "%" not in out

    def test_measured_shows_percentage_and_overlap_label(self, capsys):
        print_conclusion("Some conclusion text.", 0.75)
        out = capsys.readouterr().out
        assert "75.0%" in out
        assert "round vocabulary overlap" in out


class TestJudgeNodeFallback:
    def test_judge_without_llm_writes_derived_conclusion(self):
        state = make_state(stop_after_round=1)  # one round: overlap not measurable
        judge = JudgeNode(llm_client=None)
        command = judge(state)

        new_messages = command.update["messages"][len(state["messages"]) :]
        assert len(new_messages) == 1
        content = new_messages[0]["content"]
        assert new_messages[0]["agent_name"] == "Judge"
        assert "Chocolate wins on flavor depth" in content
        assert "no measured consensus" in content
        assert OLD_TEMPLATE_FRAGMENT not in content

    def test_judge_without_llm_measured_overlap_in_conclusion(self):
        state = make_state(stop_after_round=2)
        state["current_round"] = 2
        judge = JudgeNode(llm_client=None)
        command = judge(state)

        content = command.update["messages"][-1]["content"]
        assert "Consensus (round vocabulary overlap)" in content
