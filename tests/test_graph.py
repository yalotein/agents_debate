"""Debate graph shape and round accounting.

Runs the real compiled LangGraph with fake agents, so it needs no `claude`
CLI, no API key and no network. Two defects these tests pin:

- the round advanced after every single speech, so 3 agents x 5 rounds
  delivered 8 speeches instead of 15;
- no recursion_limit was passed, so anything past ~8 rounds died with
  GraphRecursionError after every speech had already been paid for.
"""

import contextlib
import io
from collections import Counter

import pytest

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.state import DebateStage
from agents_debate.engine.moderator import ModeratorNode
from agents_debate.engine.termination import round_complete
from agents_debate.engine import DebateOrchestrator
from agents_debate.engine.graph import graph_step_limit

VOCABULARY = [
    "policy",
    "budget",
    "risk",
    "evidence",
    "timeline",
    "market",
    "ethics",
    "safety",
    "cost",
    "growth",
    "data",
    "trial",
    "patient",
    "model",
    "scale",
    "team",
    "proof",
    "signal",
]


class VariedAgent:
    """Says something different each round, like a real debater."""

    def __init__(self, name: str, seed: int):
        self.name = name
        self.stance = "neutral"
        self.role = "participant"
        self.provider = None
        self.seed = seed

    def generate_response(self, state, memory_context=None, extra_context=None):
        round_number = state["current_round"]
        words = [
            VOCABULARY[(self.seed * 7 + round_number * 5 + i) % len(VOCABULARY)] for i in range(6)
        ]
        return (f"{self.name} round {round_number}: " + " ".join(words), [])


class RepetitiveAgent:
    """Repeats itself word for word; the overlap is 1.0, which never stops a debate (B16)."""

    def __init__(self, name: str, seed: int = 0):
        self.name = name
        self.stance = "neutral"
        self.role = "participant"
        self.provider = None

    def generate_response(self, state, memory_context=None, extra_context=None):
        return ("we agree on the budget and the timeline", [])


def run_debate(
    agent_count: int,
    max_rounds: int,
    *,
    agent_cls=VariedAgent,
    brief: str = "",
):
    """Drive the real graph with fakes; return (result, agent names)."""
    names = [f"A{i}" for i in range(agent_count)]
    config = DebateConfig(
        topic="test topic",
        description=brief or None,
        agents=[AgentConfig(name=n, role="participant") for n in names],
        termination=TerminationConfig(max_rounds=max_rounds),
    )
    orchestrator = DebateOrchestrator()
    with contextlib.redirect_stdout(io.StringIO()):
        orchestrator.setup(
            config, prebuilt_agents={n: agent_cls(n, i) for i, n in enumerate(names)}
        )
        result = orchestrator.run_debate()
    return result, names


def speeches(result, names):
    return [m for m in result["state"]["messages"] if m["agent_name"] in names]


class TestGraphShape:
    def test_nodes_are_moderator_judge_and_one_per_agent(self):
        names = ["Alice", "Bob"]
        config = DebateConfig(topic="t", agents=[AgentConfig(name=n, role="r") for n in names])
        orchestrator = DebateOrchestrator()
        with contextlib.redirect_stdout(io.StringIO()):
            orchestrator.setup(
                config, prebuilt_agents={n: VariedAgent(n, i) for i, n in enumerate(names)}
            )
        nodes = set(orchestrator.graph.get_graph().nodes)
        assert {"moderator", "judge_node", "agent_Alice", "agent_Bob"} <= nodes


class TestRoundAccounting:
    @pytest.mark.parametrize("agent_count,max_rounds", [(3, 5), (2, 3), (4, 2), (2, 1), (3, 10)])
    def test_every_agent_speaks_in_every_round(self, agent_count, max_rounds):
        result, names = run_debate(agent_count, max_rounds)
        assert result["success"], result.get("error")

        spoken = speeches(result, names)
        assert len(spoken) == agent_count * max_rounds

        per_round = Counter(m["round_number"] for m in spoken)
        assert sorted(per_round) == list(range(1, max_rounds + 1))
        assert set(per_round.values()) == {agent_count}

        per_agent = Counter(m["agent_name"] for m in spoken)
        assert set(per_agent.values()) == {max_rounds}

    def test_eight_seats_and_a_full_length_brief_run(self):
        """I-061: the engine runs what the design names, 8 debater seats (design 10 section 6) and
        a 20,000-character decision brief, and every seat still speaks in every round."""
        result, names = run_debate(8, 3, brief="x" * 20_000)
        assert result["success"], result.get("error")
        spoken = speeches(result, names)
        assert len(spoken) == 8 * 3
        assert set(Counter(m["agent_name"] for m in spoken).values()) == {3}

    def test_the_first_speaker_moves_one_seat_each_round(self):
        result, names = run_debate(4, 3)

        assert result["success"], result.get("error")
        spoken = speeches(result, names)
        assert len(spoken) == len(names) * 3
        for round_number in (1, 2, 3):
            assert [
                message["agent_name"]
                for message in spoken
                if message["round_number"] == round_number
            ] == names[round_number - 1 :] + names[
                : round_number - 1
            ]  # ruling A5

    def test_human_interrupts_do_not_advance_the_round(self):
        """A Human message must not count toward "everyone has spoken"."""
        state = {
            "agents": {"A": {"is_active": True}, "B": {"is_active": True}},
            "agent_order": ["A", "B"],
            "current_round": 1,
            "messages": [
                {"agent_name": "A", "role": "agent", "round_number": 1, "content": "x"},
                {"agent_name": "Human", "role": "agent", "round_number": 1, "content": "wait"},
            ],
        }
        assert round_complete(state) is False

        state["messages"].append(
            {"agent_name": "B", "role": "agent", "round_number": 1, "content": "y"}
        )
        assert round_complete(state) is True


class TestStageLadder:
    def test_stage_follows_round_position_not_a_fixed_ladder(self):
        assert ModeratorNode.stage_for_round(1, 20) == DebateStage.OPENING
        assert ModeratorNode.stage_for_round(20, 20) == DebateStage.CLOSING
        assert ModeratorNode.stage_for_round(2, 20) == DebateStage.CROSS_EXAM
        middle = {ModeratorNode.stage_for_round(r, 20) for r in range(3, 20)}
        assert middle == {DebateStage.REBUTTAL}

    def test_long_debate_does_not_conclude_early(self):
        result, names = run_debate(2, 8)
        stages = {m["stage"] for m in speeches(result, names)}
        assert DebateStage.CLOSING in stages
        # The old ladder concluded on round 5 regardless of max_rounds.
        assert len(speeches(result, names)) == 16


class TestRecursionLimit:
    def test_limit_scales_with_agents_and_rounds(self):
        assert graph_step_limit(3, 5) > 25
        assert graph_step_limit(6, 20) > graph_step_limit(3, 5)

    def test_ten_interventions_still_reach_the_judge(self):
        """RC-02: interventions ride inside the next speech and cost no graph step."""
        sent = []

        def room(_seat):
            if len(sent) >= 10:
                return []
            sent.append(len(sent))
            return [{"id": f"i{len(sent)}", "sender": "Lin", "kind": "comment",
                     "text": f"human note {len(sent)}"}]  # fmt: skip

        names = ["A0", "A1", "A2"]
        config = DebateConfig(
            topic="t",
            agents=[AgentConfig(name=n, role="participant") for n in names],
            termination=TerminationConfig(max_rounds=5),
        )
        orchestrator = DebateOrchestrator()
        orchestrator.room = room
        with contextlib.redirect_stdout(io.StringIO()):
            orchestrator.setup(
                config, prebuilt_agents={n: VariedAgent(n, i) for i, n in enumerate(names)}
            )
            result = orchestrator.run_debate()

        assert len(sent) == 10
        assert result["success"], result.get("error")
        assert len(speeches(result, names)) == 15
        messages = result["state"]["messages"]
        assert len([m for m in messages if m["agent_name"] == "Human"]) == 10
        assert any(m["agent_name"] == "Judge" for m in messages)

    def test_long_debate_completes_without_recursion_error(self):
        result, names = run_debate(6, 20)
        assert result["success"], result.get("error")
        assert len(speeches(result, names)) == 120


class TestNoEarlyStop:
    def test_repetitive_debate_runs_every_round_and_only_reports_the_overlap(self):
        result, names = run_debate(3, 10, agent_cls=RepetitiveAgent)
        status = result["state"]["termination_status"]
        assert len(speeches(result, names)) == 30
        assert status["code"] == "max_rounds"
        assert status["consensus_level"] == 1.0

    def test_varied_debate_runs_to_max_rounds(self):
        result, names = run_debate(3, 5)
        assert len(speeches(result, names)) == 15
        # Consensus is measured, not the old hardcoded 0.5.
        assert 0.0 < result["state"]["termination_status"]["consensus_level"] <= 1.0
