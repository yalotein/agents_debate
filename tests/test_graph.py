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
import json
from collections import Counter

import pytest

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import get_message_gateway, reset_message_gateway
from agents_debate.core.state import DebateStage
from agents_debate.nodes.moderator_node import ModeratorNode
from agents_debate.orchestrator import DebateOrchestrator, graph_recursion_limit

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

    def generate_response(self, state, memory_context=None):
        round_number = state["current_round"]
        words = [
            VOCABULARY[(self.seed * 7 + round_number * 5 + i) % len(VOCABULARY)] for i in range(6)
        ]
        return (f"{self.name} round {round_number}: " + " ".join(words), [])


class RepetitiveAgent:
    """Repeats itself, which is what convergence detection is for."""

    def __init__(self, name: str, seed: int = 0):
        self.name = name
        self.stance = "neutral"
        self.role = "participant"
        self.provider = None

    def generate_response(self, state, memory_context=None):
        return ("we agree on the budget and the timeline", [])


def run_debate(
    agent_count: int,
    max_rounds: int,
    *,
    early_stop=False,
    shuffle_speakers=False,
    shuffle_seed=None,
    agent_cls=VariedAgent,
):
    """Drive the real graph with fakes; return (result, agent names)."""
    reset_message_gateway()
    names = [f"A{i}" for i in range(agent_count)]
    config = DebateConfig(
        topic="test topic",
        agents=[AgentConfig(name=n, role="participant") for n in names],
        termination=TerminationConfig(max_rounds=max_rounds, enable_early_termination=early_stop),
        shuffle_speakers=shuffle_speakers,
        shuffle_seed=shuffle_seed,
    )
    orchestrator = DebateOrchestrator(use_provider_agent=True)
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
        reset_message_gateway()
        names = ["Alice", "Bob"]
        config = DebateConfig(topic="t", agents=[AgentConfig(name=n, role="r") for n in names])
        orchestrator = DebateOrchestrator(use_provider_agent=True)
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

    def test_fixed_order_is_preserved_in_each_round(self):
        result, names = run_debate(4, 3, shuffle_speakers=False)

        assert result["success"], result.get("error")
        spoken = speeches(result, names)
        assert len(spoken) == len(names) * 3
        for round_number in (1, 2, 3):
            assert [
                message["agent_name"]
                for message in spoken
                if message["round_number"] == round_number
            ] == names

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
        assert ModeratorNode._round_complete(state) is False

        state["messages"].append(
            {"agent_name": "B", "role": "agent", "round_number": 1, "content": "y"}
        )
        assert ModeratorNode._round_complete(state) is True

    def test_configured_shuffle_changes_round_order_and_keeps_speaker_accounting(self):
        result, names = run_debate(
            4,
            2,
            shuffle_speakers=True,
            shuffle_seed=0,
        )

        assert result["success"], result.get("error")
        spoken = speeches(result, names)
        round_orders = [
            [message["agent_name"] for message in spoken if message["round_number"] == round_number]
            for round_number in (1, 2)
        ]
        assert round_orders[0] == ["A3", "A0", "A2", "A1"]
        assert round_orders[1] == ["A0", "A2", "A1", "A3"]
        assert all(sorted(order) == sorted(names) for order in round_orders)
        assert [record["round"] for record in result["state"]["shuffle_history"]] == [1, 2]
        assert [record["order"] for record in result["state"]["shuffle_history"]] == round_orders

    def test_unseeded_shuffle_records_the_actual_order_for_every_round(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        result, names = run_debate(4, 3, shuffle_speakers=True)

        assert result["success"], result.get("error")
        spoken = speeches(result, names)
        round_orders = [
            [message["agent_name"] for message in spoken if message["round_number"] == round_number]
            for round_number in (1, 2, 3)
        ]
        history = result["state"]["shuffle_history"]
        assert [record["round"] for record in history] == [1, 2, 3]
        assert [record["order"] for record in history] == round_orders
        assert all(len(order) == len(names) and set(order) == set(names) for order in round_orders)
        assert len(spoken) == len(names) * 3
        with open(result["export_path"], encoding="utf-8") as archive_file:
            archive = json.load(archive_file)
        assert archive["shuffle_history"] == history


class TestStageLadder:
    def test_stage_follows_round_position_not_a_fixed_ladder(self):
        assert ModeratorNode.stage_for_round(1, 20) == DebateStage.OPENING
        assert ModeratorNode.stage_for_round(20, 20) == DebateStage.CLOSING
        middle = {ModeratorNode.stage_for_round(r, 20) for r in range(2, 20)}
        assert middle == {DebateStage.REBUTTAL, DebateStage.COUNTER, DebateStage.ADDITIONAL}

    def test_long_debate_does_not_conclude_early(self):
        result, names = run_debate(2, 8)
        stages = {m["stage"] for m in speeches(result, names)}
        assert DebateStage.CLOSING in stages
        # The old ladder concluded on round 5 regardless of max_rounds.
        assert len(speeches(result, names)) == 16


class TestRecursionLimit:
    def test_limit_scales_with_agents_and_rounds(self):
        assert graph_recursion_limit(3, 5) > 25
        assert graph_recursion_limit(6, 20) > graph_recursion_limit(3, 5)

    def test_ten_interruptions_still_reach_the_judge(self):
        """RC-02: the fourth interruption used to exhaust the step budget."""
        reset_message_gateway()
        gateway = get_message_gateway()
        sent = []
        original = gateway.set_current_speaker

        def speaker_then_interrupt(name):
            original(name)
            if len(sent) < 10:  # pending when the next agent node starts
                sent.append(gateway.request_interrupt(f"human note {len(sent)}", source="human"))

        gateway.set_current_speaker = speaker_then_interrupt
        names = ["A0", "A1", "A2"]
        config = DebateConfig(
            topic="t",
            agents=[AgentConfig(name=n, role="participant") for n in names],
            termination=TerminationConfig(max_rounds=5, enable_early_termination=False),
        )
        orchestrator = DebateOrchestrator(use_provider_agent=True, post_speech_delay=0)
        with contextlib.redirect_stdout(io.StringIO()):
            orchestrator.setup(
                config, prebuilt_agents={n: VariedAgent(n, i) for i, n in enumerate(names)}
            )
            result = orchestrator.run_debate()
        reset_message_gateway()

        assert sent == [True] * 10
        assert result["success"], result.get("error")
        assert len(speeches(result, names)) == 15
        messages = result["state"]["messages"]
        assert len([m for m in messages if m["agent_name"] == "Human"]) == 10
        assert any(m["agent_name"] == "Judge" for m in messages)

    def test_long_debate_completes_without_recursion_error(self):
        result, names = run_debate(6, 20)
        assert result["success"], result.get("error")
        assert len(speeches(result, names)) == 120


class TestConvergence:
    def test_repetitive_debate_stops_early_with_a_reason(self):
        result, names = run_debate(3, 10, early_stop=True, agent_cls=RepetitiveAgent)
        status = result["state"]["termination_status"]
        assert len(speeches(result, names)) < 30
        assert "converged" in (status.get("reason") or "")
        assert status["consensus_level"] > 0.85

    def test_varied_debate_runs_to_max_rounds(self):
        result, names = run_debate(3, 5, early_stop=True)
        assert len(speeches(result, names)) == 15
        # Consensus is measured, not the old hardcoded 0.5.
        assert 0.0 < result["state"]["termination_status"]["consensus_level"] <= 1.0
