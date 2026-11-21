"""Honest conclusions and consensus labels (plan M5.3).

The 2026-10-04 review found the judge's fallback conclusion was a fixed
template ("there are still differences on core issues... Further discussion
or compromise solutions are recommended") that no analysis produced, and the
consensus header printed a percentage even when nothing was measured (the
fallback even printed a fabricated 30%).

These tests pin:

- the facts under the "no synthesis" line are derived from state: per-agent
  stance, speech count, one-line last position, rounds, termination reason,
  consensus line (the judge seat itself is pinned in tests/protocol/test_judge.py);
- a level is printed only when the round-vocabulary overlap was actually
  measurable; otherwise the label says "no measured consensus".
"""

import json

from agents_debate.core.state import create_initial_state, create_message
from agents_debate.prompts import CONCLUSION_PROMPT_TEMPLATE, JUDGE_SYSTEM_PROMPT
from agents_debate.engine.judge import (
    NO_SYNTHESIS_LINE,
    JudgeNode,
    build_computed_facts,
)
from agents_debate.engine.termination import measured_consensus
from agents_debate.providers.base import AgentResult
from agents_debate.utils.export import DebateExporter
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
        conclusion = build_computed_facts(state, consensus=None)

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

    def test_makes_no_recommendation(self):
        conclusion = build_computed_facts(make_state(), consensus=None).lower()
        assert "recommend" not in conclusion and "judge" not in conclusion

    def test_measured_consensus_line(self):
        conclusion = build_computed_facts(make_state(), consensus=0.5)
        assert "Round vocabulary overlap (not agreement): 50%" in conclusion
        assert "not measured" not in conclusion

    def test_unmeasured_consensus_line(self):
        conclusion = build_computed_facts(make_state(), consensus=None)
        assert "Round vocabulary overlap: not measured" in conclusion

    def test_silent_agent_gets_explicit_marker(self):
        state = make_state()
        state["agents"]["Quiet"] = dict(state["agents"]["Pro"])
        state["agents"]["Quiet"]["name"] = "Quiet"
        state["agents"]["Quiet"]["speaks_count"] = 0
        conclusion = build_computed_facts(state, consensus=None)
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
        conclusion = build_computed_facts(state, consensus=None)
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
        assert "Round vocabulary overlap: not measured" in out
        assert "%" not in out

    def test_measured_shows_percentage_and_overlap_label(self, capsys):
        print_conclusion("Some conclusion text.", 0.75)
        out = capsys.readouterr().out
        assert "75.0%" in out
        assert "Round vocabulary overlap (not agreement)" in out


class TestJudgeNodeNoSynthesis:
    def test_judge_without_provider_writes_honest_line_and_facts(self):
        state = make_state(stop_after_round=1)  # one round: overlap not measurable
        judge = JudgeNode(None)
        command = judge(state)

        new_messages = command.update["messages"][len(state["messages"]) :]
        assert len(new_messages) == 1
        content = new_messages[0]["content"]
        assert new_messages[0]["agent_name"] == "Judge"
        assert content.startswith(NO_SYNTHESIS_LINE)
        assert new_messages[0]["metadata"]["synthesis"]["reason"] == "JUDGE_ABSENT"
        assert "Chocolate wins on flavor depth" in content
        assert "Round vocabulary overlap: not measured" in content
        assert OLD_TEMPLATE_FRAGMENT not in content

    def test_judge_without_provider_measured_overlap_in_conclusion(self):
        state = make_state(stop_after_round=2)
        state["current_round"] = 2
        judge = JudgeNode(None)
        command = judge(state)

        content = command.update["messages"][-1]["content"]
        assert "Round vocabulary overlap (not agreement)" in content


def test_judge_prompts_require_uncertainty_and_no_unsupported_facts():
    for prompt in (JUDGE_SYSTEM_PROMPT, CONCLUSION_PROMPT_TEMPLATE):
        lowered = prompt.lower()
        assert "participant" in lowered
        assert "claims" in lowered or "statements" in lowered
        assert "do not" in lowered and "facts" in lowered
        assert "insufficient" in lowered
        assert "undetermined" in lowered or "cannot be determined" in lowered
        assert "unstated populations" in lowered
        assert "even when" in lowered and "plausible" in lowered
        assert "hypothesis or proposal" in lowered


def test_judge_prompts_reject_unstated_qualitative_inferences():
    for prompt in (JUDGE_SYSTEM_PROMPT, CONCLUSION_PROMPT_TEMPLATE):
        lowered = prompt.lower()
        for category in (
            "populations",
            "circumstances",
            "motivations",
            "effects",
            "causal links",
        ):
            assert category in lowered
        assert "do not invent" in lowered
        assert "hypothesis or proposal" in lowered
        assert "do not infer a participant's support" in lowered
        assert "stance is ambiguous" in lowered
        assert "possible benefit alone is not an endorsement" in lowered
        assert "only categories explicitly identified" in lowered
        assert "do not infer a speaker's occupation, group membership, or affiliation" in lowered
        assert "does not make the speaker a business owner" in lowered


def test_export_keeps_flow_score_separate_from_measured_round_overlap(tmp_path):
    state = make_state(stop_after_round=2)
    state["current_round"] = 2
    state["termination_status"]["consensus_level"] = 0.99
    expected_overlap = measured_consensus(state)
    assert expected_overlap is not None and expected_overlap != 0.99

    archive_path = DebateExporter.export_to_json(state, str(tmp_path / "debate.json"))
    archive = json.loads(open(archive_path, encoding="utf-8").read())

    assert archive["termination"]["consensus_level"] == 0.99
    assert archive["termination"]["round_vocabulary_overlap"] == expected_overlap
    assert archive["termination"]["round_vocabulary_overlap_measured"] is True


def _answer(text):
    return AgentResult(success=True, result=text, trajectory=[], metadata={})


def test_judge_node_sends_evidence_boundaries_to_the_judge_cli():
    class PromptCaptureProvider:
        system_prompt = ""
        prompt = ""

        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            self.prompt = instruction
            self.system_prompt = system_prompt or ""
            return _answer("The discussion does not provide enough evidence to decide.")

    client = PromptCaptureProvider()
    JudgeNode(client)(make_state(stop_after_round=1))

    assert "participant claims" in client.system_prompt.lower()
    assert "insufficient" in client.system_prompt.lower()
    assert "unstated populations" in client.system_prompt.lower()
    assert "hypothesis or proposal" in client.system_prompt.lower()
    assert "do not infer a participant's support" in client.system_prompt.lower()
    assert "possible benefit alone is not an endorsement" in client.system_prompt.lower()
    assert "do not introduce outside facts" in client.prompt.lower()
    assert "unstated populations" in client.prompt.lower()
    assert "hypothesis or proposal" in client.prompt.lower()
    assert "stance is ambiguous" in client.prompt.lower()
    assert "only categories explicitly identified" in client.prompt.lower()
    assert "avoid a definitive factual conclusion" in client.prompt.lower()


class _ClosingMemory:
    """Records what the judge hands to memory at close."""

    enabled = False  # memory turned off mid-debate: the final write is still tried

    def __init__(self):
        self.closed = []

    def close_investigation(self, conclusion=None, decided=True):
        self.closed.append((conclusion, decided))
        return True


def _state_with_human_debater():
    state = make_state(stop_after_round=1)
    state["agents"]["Con"]["is_human"] = True
    return state


def test_no_synthesis_stores_nothing_in_memory():
    memory = _ClosingMemory()
    state = _state_with_human_debater()

    result = JudgeNode(None, memory_client=memory)(state)

    assert memory.closed == [(None, True)], "the no-synthesis facts never reach memory"
    # The local transcript still keeps the human's line.
    assert "Vanilla is far more versatile" in result.update["messages"][-1]["content"]


def test_verdict_is_not_stored_when_a_human_took_a_seat():
    verdict = 'Verdict that may quote the human.\n```json\n{"recommendation": "Pick A.", "confidence": 0.5}\n```'

    class Provider:
        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            return _answer(verdict)

    memory = _ClosingMemory()
    JudgeNode(Provider(), memory_client=memory)(_state_with_human_debater())
    assert memory.closed == [(None, True)]

    memory = _ClosingMemory()
    JudgeNode(Provider(), memory_client=memory)(make_state(stop_after_round=1))
    [(stored, decided)] = memory.closed
    assert decided is True and "Verdict that may quote the human." in stored


def test_no_synthesis_result_is_posted_to_the_feishu_group():
    """Without a verdict the honest line and the facts still reach the group (RC-16)."""
    sent = []

    class Bot:
        def send_message(self, chat_id, content, msg_type="text"):
            sent.append((chat_id, content))

    class Bots:
        def get_all_bots(self):
            return {"bot_0": Bot()}

    state = make_state(stop_after_round=1)
    command = JudgeNode(None, feishu_chat_id="oc_group", feishu_bot_manager=Bots())(state)

    assert sent == [("oc_group", command.update["messages"][-1]["content"])]
    assert "Chocolate wins on flavor depth" in sent[0][1]


def test_the_summary_prints_no_early_stop_score(monkeypatch):
    """F14: the early stop is gone (B16), so the summary names no score for it."""
    import io

    from rich.console import Console

    from agents_debate.utils import display

    captured = io.StringIO()
    monkeypatch.setattr(display, "console", Console(file=captured, force_terminal=False))
    state = create_initial_state(topic="t", agents=[{"name": "A", "stance": "neutral"}], config={})
    state["termination_status"]["consensus_level"] = 0.37
    display.print_debate_summary(state)
    assert "37" not in captured.getvalue()
    assert "Early-stop" not in captured.getvalue()
