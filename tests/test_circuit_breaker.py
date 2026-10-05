"""Agent failure circuit-breaker.

A dead provider (bad API key, missing CLI) used to fail forever: the
agent_node catch-all posted "(Speech failed: ...)" and the moderator kept
selecting the same agent. After MAX_CONSECUTIVE_FAILURES the agent is
deactivated (is_active=False) so the debate continues without it.
"""

from agents_debate.core.state import create_initial_state
from agents_debate.nodes.agent_node import (
    MAX_CONSECUTIVE_FAILURES,
    create_agent_node,
)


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


def make_state():
    return create_initial_state(
        topic="circuit breaking",
        agents=[{"name": "Broken", "stance": "neutral", "role": "Tester"}],
        config={},
    )


def run_times(agent, state, n):
    node = create_agent_node(agent)
    for _ in range(n):
        command = node(state)
        for key, value in command.update.items():
            state[key] = value
    return state


def test_agent_deactivated_after_three_consecutive_failures():
    state = run_times(FakeAgent("Broken"), make_state(), MAX_CONSECUTIVE_FAILURES)
    assert state["agents"]["Broken"]["is_active"] is False
    deactivation = [m for m in state["messages"] if "deactivated" in m["content"]]
    assert deactivation, "no system message announced the deactivation"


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


def test_counter_initialized_in_state_factory():
    state = make_state()
    assert state["agents"]["Broken"]["consecutive_failures"] == 0
