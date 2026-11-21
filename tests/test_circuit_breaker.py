"""Agent failure circuit-breaker.

A dead provider (bad API key, missing CLI) used to fail forever: the
agent_node catch-all posted "(Speech failed: ...)" and the moderator kept
selecting the same agent. Three consecutive failures open the circuit; the
agent gets one half-open probe after one round, then closes on success or
reopens on failure.
"""

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.core.state import create_initial_state
from agents_debate.core.state import DebateStage
from agents_debate.engine.accept import MAX_CONSECUTIVE_FAILURES
from agents_debate.engine.speaker import create_agent_node
from agents_debate.engine.moderator import ModeratorNode
from agents_debate.providers.base import AgentResult


class FakeAgent:
    def __init__(self, name, fail=True):
        self.name = name
        self.stance = "neutral"
        self.role = "Tester"
        self.fail = fail

    def generate_response(self, state, memory_context=None, extra_context=None):
        if self.fail:
            raise RuntimeError("provider is dead")
        return "a perfectly fine speech", []


def make_state(names=("Broken",)):
    return create_initial_state(
        topic="circuit breaking",
        agents=[{"name": name, "stance": "neutral", "role": "Tester"} for name in names],
        config={},
    )


def run_times(agent, state, n):
    gateway = MessageGateway()
    agent.message_gateway = gateway  # production wiring (orchestrator.setup)
    node = create_agent_node(agent, message_gateway=gateway)
    for _ in range(n):
        command = node(state)
        for key, value in command.update.items():
            state[key] = value
    return state


def test_provider_exception_content_is_not_logged_or_archived(capsys):
    marker = "PRIVATE_PROVIDER_EXCEPTION_CANARY"
    private_name = "PRIVATE_AGENT_NAME_CANARY"

    class LeakyErrorAgent(FakeAgent):
        def generate_response(self, state, memory_context=None, extra_context=None):
            raise RuntimeError(marker)

    state = run_times(LeakyErrorAgent(private_name), make_state(), 1)
    output = capsys.readouterr().out

    assert marker not in output
    assert private_name not in output
    assert marker not in state["messages"][-1]["content"]


def test_agent_deactivated_after_three_consecutive_failures():
    state = run_times(FakeAgent("Broken"), make_state(), MAX_CONSECUTIVE_FAILURES)
    assert state["agents"]["Broken"]["is_active"] is False
    assert state["agents"]["Broken"]["circuit_state"] == "open"
    opened = [m for m in state["messages"] if "circuit is open" in m["content"]]
    assert opened, "no system message announced the open circuit"


def test_failed_cli_call_opens_the_circuit_through_a_real_provider_agent(capsys):
    class FailingProvider:
        def call_agent(self, instruction, system_prompt=None, **kwargs):
            return AgentResult(
                success=False,
                result="",
                trajectory=[],
                metadata={},
                error="Claude Code CLI exited with status 1",
            )

        def stop(self):
            pass

    agent = ProviderAgent(name="Broken", persona="a tester", provider=FailingProvider())
    state = run_times(agent, make_state(), MAX_CONSECUTIVE_FAILURES)

    speeches = [m["content"] for m in state["messages"] if m["agent_name"] == "Broken"]
    assert speeches and all(c.startswith("(Speech failed;") for c in speeches)
    assert not any("failed to speak" in c for c in speeches)
    assert state["agents"]["Broken"]["circuit_state"] == "open"


def test_two_failures_stay_active():
    state = run_times(FakeAgent("Broken"), make_state(), MAX_CONSECUTIVE_FAILURES - 1)
    assert state["agents"]["Broken"]["is_active"] is True


def test_success_resets_the_counter():
    agent = FakeAgent("Broken")
    state = run_times(agent, make_state(), MAX_CONSECUTIVE_FAILURES - 1)
    assert state["agents"]["Broken"].get("consecutive_failures") == 2

    agent.fail = False
    state = run_times(agent, state, 1)
    assert state["agents"]["Broken"]["consecutive_failures"] == 0
    assert state["agents"]["Broken"]["is_active"] is True

    # Two more failures after the reset must not reach the threshold.
    agent.fail = True
    state = run_times(agent, state, MAX_CONSECUTIVE_FAILURES - 1)
    assert state["agents"]["Broken"]["is_active"] is True


def test_open_circuit_enters_half_open_at_recovery_round_and_closes_on_success():
    state = make_state(("Other", "Broken"))
    agent = FakeAgent("Broken")
    state = run_times(agent, state, MAX_CONSECUTIVE_FAILURES)
    assert state["agents"]["Broken"]["circuit_state"] == "open"

    state["current_stage"] = DebateStage.REBUTTAL
    state["current_round"] = state["agents"]["Broken"]["circuit_reopen_round"]
    state["current_speaker"] = "Other"

    class NoMentions:
        @staticmethod
        def has_pending_messages(_name):
            return False

    command = ModeratorNode(message_gateway=NoMentions())._select_next_speaker(state)
    assert command.goto == "agent_Broken"
    recovered_agents = command.update["agents"]
    assert recovered_agents["Broken"]["is_active"] is True
    assert recovered_agents["Broken"]["circuit_state"] == "half_open"

    state.update(command.update)
    agent.fail = False
    state = run_times(agent, state, 1)
    assert state["agents"]["Broken"]["is_active"] is True
    assert state["agents"]["Broken"]["circuit_state"] == "closed"
    assert state["agents"]["Broken"]["consecutive_failures"] == 0


def test_failed_half_open_probe_reopens_until_next_round():
    state = make_state(("Other", "Broken"))
    agent = FakeAgent("Broken")
    state = run_times(agent, state, MAX_CONSECUTIVE_FAILURES)
    state["current_stage"] = DebateStage.REBUTTAL
    state["current_round"] = state["agents"]["Broken"]["circuit_reopen_round"]
    state["current_speaker"] = "Other"

    class NoMentions:
        @staticmethod
        def has_pending_messages(_name):
            return False

    command = ModeratorNode(message_gateway=NoMentions())._select_next_speaker(state)
    state.update(command.update)
    state = run_times(agent, state, 1)
    assert state["agents"]["Broken"]["is_active"] is False
    assert state["agents"]["Broken"]["circuit_state"] == "open"
    assert state["agents"]["Broken"]["circuit_reopen_round"] == state["current_round"] + 1


def test_counter_initialized_in_state_factory():
    state = make_state()
    assert state["agents"]["Broken"]["consecutive_failures"] == 0
    assert state["agents"]["Broken"]["circuit_state"] == "closed"
    assert state["agents"]["Broken"]["circuit_reopen_round"] is None
